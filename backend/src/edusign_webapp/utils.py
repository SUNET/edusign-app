# -*- coding: utf-8 -*-
#
# Copyright (c) 2020 SUNET
# All rights reserved.
#
#   Redistribution and use in source and binary forms, with or
#   without modification, are permitted provided that the following
#   conditions are met:
#
#     1. Redistributions of source code must retain the above copyright
#        notice, this list of conditions and the following disclaimer.
#     2. Redistributions in binary form must reproduce the above
#        copyright notice, this list of conditions and the following
#        disclaimer in the documentation and/or other materials provided
#        with the distribution.
#     3. Neither the name of the SUNET nor the names of its
#        contributors may be used to endorse or promote products derived
#        from this software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
# "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
# LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS
# FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE
# COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT,
# INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING,
# BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
# LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT
# LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN
# ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.
#
import io
import re
import time
import uuid
from base64 import b64decode, b64encode
from email.encoders import encode_base64
from email.mime.base import MIMEBase
from xml.etree import cElementTree as ET
from zlib import error as zliberror

from cryptography import x509
from flask import current_app, g, request, session
from flask_babel import gettext
from flask_mailman import EmailMultiAlternatives
from flask_misaka import markdown
from lxml import etree
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import XmlLexer
from pyhanko.pdf_utils.reader import PdfFileReader, PdfReadError

from edusign_webapp.mail_backend import ParallelEmailBackend
from edusign_webapp.validators import ssns_match


class MissingDisplayName(Exception):
    pass


class WrongSSN(Exception):
    pass


class NonWhitelisted(Exception):
    pass


def get_attr_values(attr_in_header):
    """
    To be able to pass utf8 through wsgi headers,
    we tell shibboleth to add them as b64 encoded XML elements.
    """
    vals = []
    b64 = request.headers[attr_in_header]
    attrs_b64 = b64.split(';')
    for attr_b64 in attrs_b64:
        attr_xml = b64decode(attr_b64)
        attr_val = ET.fromstring(attr_xml)
        value = attr_val.text.strip()
        vals.append(value)
    return vals


def add_attributes_to_session(check_whitelisted=True):
    """
    If the Flask session does not contain information identifying the user,
    this function will grab it from the HTTP headers, where it has been put by the
    Shibboleth SP app, and add them to the session.
    The particular info that is grabbed from the headers can be configured in a variable:
    * SIGNER_ATTRIBUTES: attributes that will be added to the session, and will be used in the signature.
    Shibboleth is configured to pass the attributes in the headers as XML snippets (to avoid encoding issues),
    so here we extract the value with ElementTree.
    Shibboleth also has to be configured to pass the organization name (corresponding to the IdP
    chosen by the user) as a header.
    If the parameter `check_whitelisted` is True, this function will check whether the identity
    extracted from the headers is whitelisted to initiate signing procedures, and in case it's not,
    will raise a ValueError.
    :param check_whitelisted: whether to check if the user is whitelisted.
    :type check_whitelisted: bool
    """
    if 'eppn' not in session:
        try:
            eppn = request.headers['Edupersonprincipalname-20']
            attr_schema = '20'
        except KeyError:
            try:
                eppn = request.headers['Edupersonprincipalname-11']
                attr_schema = '11'
            except KeyError:
                current_app.logger.error('Missing eduPersonPrincipalName from request')
                raise

        eppn = eppn.strip()
        session['eppn'] = eppn
        session['Persistent-Id'] = eppn
        session['eduPersonPrincipalName'] = eppn
        session['saml-attr-schema'] = attr_schema
        session['using-bankid'] = False
        session['using-freja'] = False
        session['ssn'] = ''
        session['personalIdentityNumber'] = ''

        current_app.logger.info(f'User {eppn} started a session')
        current_app.logger.debug(f'\n\nHEADERS\n\n{request.headers}\n\n\n\n')

        attrs = [('mail', f'Mail-{attr_schema}'), ('displayName', f'Displayname-{attr_schema}')]
        more_attrs = [
            (attr, attr.lower().capitalize() + f'-{attr_schema}')
            for attr in current_app.config[f'SIGNER_ATTRIBUTES_{attr_schema}'].values()
        ]
        more_attrs.extend(
            [
                (attr, attr.lower().capitalize() + f'-{attr_schema}')
                for attr in current_app.config[f'AUTHN_ATTRIBUTES_{attr_schema}'].values()
            ]
        )
        for attr in more_attrs:
            if attr not in attrs and attr[0] != 'eduPersonPrincipalName':
                attrs.append(attr)

        for attr_in_session, attr_in_header in attrs:
            try:
                current_app.logger.debug(
                    f'Getting attribute {attr_in_header} from request: {request.headers[attr_in_header]}'
                )
                attr_values = get_attr_values(attr_in_header)
                session[attr_in_session] = attr_values[0]
                if attr_in_session == 'mail':
                    session[attr_in_session] = session[attr_in_session].lower()
                    session['mail_aliases'] = [m.lower() for m in attr_values]
            except (KeyError, IndexError):
                current_app.logger.error(f'Missing attribute {attr_in_header} from request')
                if attr_in_session == 'displayName':
                    raise MissingDisplayName()
                raise

        if f'Maillocaladdress-{attr_schema}' in request.headers:
            addresses = get_attr_values(f'Maillocaladdress-{attr_schema}')
            session['mail_aliases'] += [m.lower() for m in addresses]

        session['mail_aliases'] = list(set(session['mail_aliases']))

        try:
            assurances = get_attr_values(f'Edupersonassurance-{attr_schema}')
        except KeyError:
            current_app.logger.error('Missing eduPersonAssurance from request')
            assurances = []
        session['eduPersonAssurance'] = assurances

        # scoped attribute: plain <affiliation>@<scope> values joined by ';'.
        # Not every IdP releases it, so a missing header is not an error.
        raw_affiliations = request.headers.get(f'Affiliation-{attr_schema}', '')
        session['eduPersonScopedAffiliation'] = [a.strip().lower() for a in raw_affiliations.split(';') if a.strip()]

        session['registrationAuthority'] = None
        reg_auth = request.headers.get('Md-Registrationauthority', None)
        if reg_auth is not None:
            session['registrationAuthority'] = reg_auth.encode('latin1').decode('utf8')

        common_attributes_to_session()

        if check_whitelisted:
            if not is_whitelisted(current_app, eppn):
                current_app.logger.info(f"User with eppn {eppn} not whitelisted")
                raise NonWhitelisted('Unauthorized user')


def common_attributes_to_session():
    session['idp'] = request.headers.get('Shib-Identity-Provider')
    if session['idp'] is None:
        current_app.logger.error('Missing Identity Provider from request')
    session['authn_context'] = request.headers.get('Shib-Authncontext-Class')
    if session['authn_context'] is None:
        current_app.logger.error('Missing AuthnContext Class from request')

    session['organizationName'] = None
    orgName = request.headers.get('Md-Organizationname', None)
    if orgName is not None:
        session['organizationName'] = orgName.encode('latin1').decode('utf8')

    current_app.logger.debug(f'Headers sent by Shibboleth SP {request.headers}')


def add_attributes_to_session_bankid_freja(invite_key, stype):
    """
    If the Flask session does not contain information identifying the user,
    this function will grab it from the invitation in the db.
    :param invite_key: key identifying the invitation in the db.
    :param stype: type of signature - bankid | freja.
    :type invite_key: str
    :type stype: str
    """
    if 'eppn' not in session:
        invite = current_app.extensions['doc_store'].get_invitation(invite_key)

        try:
            ssn = get_attr_values('Personalidentitynumber-20')[0]
        except KeyError:
            current_app.logger.error('Missing personnummer from request')
            raise

        eppn = ssn

        attr_schema = "20"

        session['eppn'] = eppn
        session['Persistent-Id'] = eppn
        session['eduPersonPrincipalName'] = eppn
        session['saml-attr-schema'] = attr_schema
        session['using-bankid'] = stype == 'bankid'
        session['using-freja'] = stype == 'freja'

        current_app.logger.info(f'User {invite["user"]["email"]} started a session')
        current_app.logger.debug(f'\n\nHEADERS\n\n{request.headers}\n\n\n\n')

        session['mail_aliases'] = [invite['user']['email']]
        session['mail'] = invite['user']['email']
        try:
            session['displayName'] = get_attr_values('Displayname-20')[0]
        except (KeyError, IndexError):
            current_app.logger.error('Missing displayName from request')
            raise MissingDisplayName()
        
        invited_ssn = invite['user'].get('ssn', '')
        # compare tolerant of personnummer format (hyphen, 10 vs 12 digits): the
        # invite form accepts several formats but the IdP returns 12 digits, so
        # an exact string compare would reject a correct but differently-typed ssn
        if invited_ssn and not ssns_match(invited_ssn, ssn):
            raise WrongSSN()

        session['ssn'] = ssn
        session['personalIdentityNumber'] = ssn

        session['eduPersonAssurance'] = []

        session['registrationAuthority'] = f"dummy-{stype}"

        common_attributes_to_session()

        # An eID login costs the inviting institution the same as an eID
        # signature, so it is recorded in the same table, attributed to
        # the scope of the invitation owner's eppn like the signatures.
        owner_eppn = invite['document'].get('owner', {}).get('eppn', '')
        if '@' in owner_eppn:
            # lowercased, as the EID_WHITELIST scopes are
            org = owner_eppn.split('@')[1].lower()
        else:
            org = 'unknown'
            current_app.logger.debug(f"Missing organization info in owner eppn: {owner_eppn}")
        current_app.extensions['doc_store'].add_signature(stype, org, '', '', '', int(time.time() * 1000))


def prepare_document(document: dict) -> dict:
    """
    Send documents to the eduSign API to be prepared for signing.

    This just uses the API client to send the request, and return error information in case
    of problems.

    :param document: a dict with metadata and contents of the document to be prepared.
    :return: a dict with the reponse obtained from the API, or with an error message.
    """
    if document['type'] == 'application/pdf':
        try:
            current_app.logger.info(f"Sending document {document['name']} for preparation for user {session['eppn']}")
            return current_app.extensions['api_client'].prepare_document(document)

        except Exception as e:
            current_app.logger.error(f'Problem preparing document: {e}')
            return {
                'error': True,
                'message': gettext('There was an error. Please try again, or contact the site administrator.'),
            }
    else:
        return {}


def get_invitations(remove_finished=False, invite_key=''):
    """
    Function that will retrieve from the db all invitations concerning the user in the current session.
    This is called from the `get_config` and `poll` views, and the results are sent to the client side app
    so it can show invitation information to the user.
    The dict returned from this function will contain 3 keys:
    * owned_multisign, with information about invitations made by the user;
    * pending_multisign, with information about invitations made to the user;
    * poll, a boolean that indicates whether the front side app should continue
      polling the backend (this is, only when there are users pending to sign
      any of the invitations).
    """
    mail_addresses = session.get('mail_aliases')
    if mail_addresses is None:
        mail_addresses = [session['mail']]
    mail_addresses = list(set(mail_addresses))
    using_bankid = session.get('using-bankid')
    using_freja = session.get('using-freja')

    if using_bankid or using_freja:
        owned = []
        invited = []
        standing = current_app.extensions['doc_store'].is_invitation_standing(invite_key)
        if standing:
            invite = current_app.extensions['doc_store'].get_invitation(invite_key, include_others=True)
            invited.append(invite['document'])
            session['mail'] = invite['user']['email']
            session['mail_aliases'] = [invite['user']['email']]
            mail_addresses = session.get('mail_aliases')
    else:
        owned = current_app.extensions['doc_store'].get_owned_documents(session['eppn'], mail_addresses)
        invited = current_app.extensions['doc_store'].get_pending_documents(mail_addresses)

    poll = False
    levels = {'none': 0, 'low': 1, 'medium': 2, 'high': 3}
    display_levels = {
        'none': gettext('None'),
        'low': gettext('Low'),
        'medium': gettext('Medium'),
        'high': gettext('High'),
    }
    for doc in invited:
        key = uuid.UUID(str(doc['key']))
        content = current_app.extensions['doc_store'].get_document_content(key)
        doc['pprinted'] = pretty_print_any(content, doc['type'])
        loa = doc['loa']
        doc['loa'] = f"{loa},{display_levels[loa]}"
        if loa != 'none' and not is_eid_session():
            required_level = levels[loa]
            # the IdP may come without a registration authority (no
            # Md-Registrationauthority header); fall back to the default LoAs,
            # as `APIClient._get_sign_request_data` does
            available_loas = current_app.config['AVAILABLE_LOAS']
            required_loa = available_loas.get(session['registrationAuthority'], available_loas['default'])[
                required_level
            ]
            if required_loa not in session['eduPersonAssurance']:
                doc['state'] = 'failed-loa'
                doc['message'] = gettext("You do not fullfil required assurance level for your user account")
        if len(doc['pending']) > 0:
            poll = True
    newowned, skipped = [], []
    current_app.logger.debug(f"Start checking {len(owned)} owned docs")
    for doc in owned:
        key = uuid.UUID(str(doc['key']))
        content = current_app.extensions['doc_store'].get_document_content(key)
        doc['pprinted'] = pretty_print_any(content, doc['type'])
        doc['loa'] = f"{doc['loa']},{display_levels[doc['loa']]}"
        current_app.logger.debug(f"Checking {doc['name']}, with {len(doc['pending'])} pending")
        if len(doc['pending']) > 0:
            poll = True

        if doc['skipfinal'] and len(doc['pending']) == 0:
            current_app.logger.debug(f"Skipping {doc['name']}")
            doc['blob'] = current_app.extensions['doc_store'].get_document_content(doc['key'])
            doc['signed_content'] = current_app.extensions['doc_store'].get_document_content(doc['key'])
            if remove_finished:
                current_app.extensions['doc_store'].remove_document(doc['key'])
            skipped.append(doc)
        else:
            newowned.append(doc)

    polling = current_app.config['POLLING']
    if polling == 'never':
        poll = False
    elif polling == 'always':
        poll = True

    return {
        'owned_multisign': newowned,
        'pending_multisign': invited,
        'skipped': skipped,
        'poll': poll,
    }


def get_previous_signatures(document: dict) -> str:
    """
    This function receives a document as a dict containing the metadata and the content,
    and analyses the content to determine whether it contains any signatures made before
    it was lodaded to eduSign.
    This will only detect some kinds of PDF signatures, among which are those made by
    the eduSign service.
    :param document: document to inspect for signatures
    :type document: dict
    :return: a string with info on the previous signatures, or empty when there where none.
    """
    content = document['blob']
    if "," in content:
        content = content.split(",")[1]

    bytes = b64decode(content, validate=True)
    pdf = io.BytesIO(bytes)
    try:
        reader = PdfFileReader(pdf)
    except (PdfReadError, zliberror) as e:
        current_app.logger.info(f"Error reading previous signatures for {document['name']}: {e}")
        return "pdf read error"
    sigs = []
    try:
        for sig in reader.embedded_regular_signatures:
            sigs.append(sig.signer_cert.subject.human_friendly)
        return "|".join(sigs)
    except Exception as e:
        current_app.logger.error(f'Problem reading previous signatures: {e}')
        return ""


def get_previous_signatures_xml(document: dict) -> str:
    """
    This function receives an XML document as a dict containing the metadata and the content,
    and analyses the content to determine whether it contains any signatures made before
    it was lodaded to eduSign.
    :param document: document to inspect for signatures
    :type document: dict
    :return: a string with info on the previous signatures, or empty when there where none.
    """
    content = document['blob']
    if "," in content:
        content = content.split(",")[1]
    content = b64decode(content)

    signature_search = ".//{http://www.w3.org/2000/09/xmldsig#}Signature"
    signatures = etree.fromstring(content).findall(signature_search)

    cert_search = ".//{http://www.w3.org/2000/09/xmldsig#}X509Certificate"
    certs = []
    for signature in signatures:
        certs.extend([cert.text for cert in signature.findall(cert_search)])

    prev_signatures = []

    for cert in certs:

        if "BEGIN CERTIFICATE" not in cert:
            cert = f"-----BEGIN CERTIFICATE-----\n{cert}\n-----END CERTIFICATE-----"

        decoded = x509.load_pem_x509_certificate(cert.encode('ascii'))

        prev_signatures.append(decoded.subject.rfc4514_string())

    prev_signatures = list(set(prev_signatures))
    if prev_signatures:
        return '|'.join(prev_signatures)

    return ""


# Converters from the raw text of a setting to the value the code uses,
# keyed by the setting's type. markdown renders as the `markdown` Jinja
# filter does on the home-<lang>.md files: raw HTML passes through.
SETTING_CONVERTERS = {
    'markdown': lambda text: str(markdown(text)),
}


def get_db_setting(name: str):
    """
    Get the value of a setting edited at runtime (admin dashboard), converted
    according to its type.

    :param name: the name of the setting
    :return: the converted value; the raw text for an unknown type; None if
             there is no setting with that name
    """
    setting = current_app.extensions['doc_store'].get_setting(name)
    if setting is None:
        return None
    convert = SETTING_CONVERTERS.get(setting['type'], lambda text: text)
    return convert(setting['value'])


def is_whitelisted(app, eppn: str) -> bool:
    """
    Check whether a given eppn is whitelisted for starting sign processes

    :param app: the Flask app
    :param eppn: the eduPersonPrincipalName
    :return: whether it is whitelisted
    """
    if 'api_call' in session and session['api_call']:
        return True

    if eppn.lower() in app.config['USER_BLACKLIST']:
        return False

    elif eppn.lower() in app.config['USER_WHITELIST']:
        return True

    if '@' not in eppn:  # BankID
        return True

    return eppn.lower().split('@')[1] in app.config['SCOPE_WHITELIST']


def is_eid_session() -> bool:
    """
    Whether the current session was opened with an eID (BankID / Freja+)
    login, see `add_attributes_to_session_bankid_freja`. Such a session has
    no eduPersonAssurance, and the LoA required by an invitation does not
    apply to it: the LoA concerns the invitees that sign with their
    institutional account.

    :return: whether this is an eID session
    """
    return str(session.get('registrationAuthority') or '').startswith('dummy-')


def is_whitelisted_for_bankid(app, eppn: str) -> bool:
    """
    Check whether a given eppn is whitelisted for inviting to sign with BankID

    :param app: the Flask app
    :param eppn: the eduPersonPrincipalName
    :return: whether it is whitelisted
    """
    if '@' not in eppn:  # BankID / Freja+
        return False

    return eppn.lower().split('@')[1] in app.config['EID_WHITELIST']


def is_allowed_eid_inviter(app, eppn: str, affiliations: list) -> bool:
    """
    Check whether a user may invite to sign with eID: their institution is in
    EID_WHITELIST, and, if EID_AFFILIATIONS restricts it, one of their
    eduPersonScopedAffiliation values is an allowed affiliation at that scope.

    :param app: the Flask app
    :param eppn: the eduPersonPrincipalName
    :param affiliations: the eduPersonScopedAffiliation values, <affiliation>@<scope>
    :return: whether the user may invite eID signatures
    """
    if not is_whitelisted_for_bankid(app, eppn):
        return False

    scope = eppn.lower().split('@')[1]
    allowed = app.config['EID_AFFILIATIONS'].get(scope)
    if allowed is None:
        return True

    wanted = {f'{affiliation}@{scope}' for affiliation in allowed}
    return any(affiliation.lower() in wanted for affiliation in affiliations)


def fix_recipients(recipients):
    reg = re.compile("^([^<]*)<([^>]*)>$")
    for i, recipient in enumerate(recipients):
        m = reg.match(recipient)
        if m is not None:
            name = m.group(1).strip().strip('"')
            mail = m.group(2).strip()
            if name == mail:
                recipients[i] = mail
    return recipients


def compose_message(
    recipients: list,
    subject: str,
    body_txt: str,
    body_html: str,
    attachment_name: str = '',
    attachment: str = '',
):
    """
    Compose a mail message,
    with the body in both plain text and html.

    :param recipients: list of recipients of the email
    :param subject: subject
    :param body_txt: plain text body
    :param body_html: html body
    :param attachment_name: the file name of the PDF to attach
    :param attachment: the contents of the PDF to attach to the message
    """
    recipients = fix_recipients(recipients)
    current_app.logger.debug(f"message to send: {recipients} -- {subject}")
    msg = EmailMultiAlternatives(subject, body_txt, current_app.config['MAIL_DEFAULT_SENDER'], recipients)
    msg.attach_alternative(body_html, 'text/html')

    if attachment and attachment_name:
        mail_file = MIMEBase('application', 'pdf')
        mail_file.set_payload(attachment)
        mail_file.add_header('Content-Disposition', 'attachment', filename=attachment_name)
        encode_base64(mail_file)
        msg.attach(mail_file)

    return msg


def sendmail(*args, **kwargs):
    """
    Compose a mail message and send it.
    The arguments are the same as those for `compose_message`.
    """
    msg = compose_message(*args, **kwargs)

    current_app.logger.debug(f"Email to be sent:\n\n{msg.message().as_string()}\n\n")

    if current_app.config['ENVIRONMENT'] == 'e2e':
        if 'messages' in current_app.extensions['email_msgs']:
            current_app.extensions['email_msgs']['messages'].append({'message': msg.message().as_string()})
        else:
            current_app.extensions['email_msgs'] = {'messages': [{'message': msg.message().as_string()}]}

    else:
        msg.send()


def sendmail_bulk(msgs_data: list):
    """
    Compose a number of mail messages and send it.

    :param msgs: a list of arguments for `compose_message`.
    """
    msgs = []

    for args, kwargs in msgs_data:
        msg = compose_message(*args, **kwargs)
        msgs.append(msg)

    if current_app.config['ENVIRONMENT'] == 'e2e':
        if 'messages' in current_app.extensions['email_msgs']:
            current_app.extensions['email_msgs']['messages'].extend(
                [{'message': msg.message().as_string()} for msg in msgs]
            )
        else:
            current_app.extensions['email_msgs'] = {
                'messages': [{'message': msg.message().as_string()} for msg in msgs]
            }

    else:
        dummy = False
        if current_app.config['MAIL_BACKEND'] == 'dummy':
            dummy = True
            conn = current_app.extensions['mailer'].get_connection(backend='dummy')
        else:
            conn = current_app.extensions['mailer'].get_connection(backend=ParallelEmailBackend)

        if dummy:
            conn.send_messages(msgs)
        else:
            conn.send_messages_in_parallel(msgs)
        conn.close()


def get_authn_context(docs) -> list:
    """
    Get the authentication context classes to send to the `create` API method.

    :param docs: list of dicts with the data for the documents to be signed.
    :return: a list with the authn context classes
    """
    if is_eid_session():
        return [session['authn_context']]

    levels = {'none': 0, 'low': 1, 'medium': 2, 'high': 3}
    for doc in docs:
        key = uuid.UUID(doc['key'])
        required = current_app.extensions['doc_store'].get_loa(key)
        required_level = levels[required]
        if required_level == 3:
            return ['https://refeds.org/profile/mfa']

    return [session['authn_context']]



def get_required_assurance(docs: list) -> str:
    """
    Get the eduPersonAssurance values to send to the `create` API method.
    If some of the docs to be signed are invitations and have a requirement
    for some minimum assurance, use the highest of them. Otherwise do not
    require any level of assurance.

    :param docs: list of dicts with the data for the documents to be signed.
    :return: the required level of assurance
    """
    if is_eid_session():
        return 'none'

    assurance = 0
    required_assurance = 'none'
    levels = {'none': 0, 'low': 1, 'medium': 2, 'high': 3}
    for doc in docs:
        key = uuid.UUID(doc['key'])
        required = current_app.extensions['doc_store'].get_loa(key)
        required_level = levels[required]
        if required_level > assurance:
            assurance = required_level
            required_assurance = required

    current_app.logger.debug(f"Required assurance: {required_assurance}")

    return required_assurance


def pretty_print_xml(content):
    """
    pretty print XML doc as HTML

    :param content: XML doc base64 encoded
    """
    if "," in content:
        content = content.split(",")[1]

    xmlstr_pre = b64decode(content)
    parser = etree.XMLParser(remove_blank_text=True)
    root = etree.fromstring(xmlstr_pre, parser)
    etree.indent(root)
    xmlstr = etree.tounicode(root, pretty_print=True)
    xml = highlight(
        xmlstr,
        XmlLexer(),
        HtmlFormatter(full=True,
                      linenos='inline',
                      classprefix="xml-preview-",
                      prestyles="font-family: monospace;"),
    )
    html = b64encode(xml.encode('ascii', 'xmlcharrefreplace'))

    return html


def pretty_print_any(content, doctype):
    """
    pretty print XML doc as HTML only if the content is XML

    :param content: XML doc base64 encoded
    """
    if doctype == 'application/pdf':
        pprinted = 'not-needed-for-pdf'
    else:
        pprinted = pretty_print_xml(content)

    return pprinted
