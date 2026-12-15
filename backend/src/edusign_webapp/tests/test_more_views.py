# -*- coding: utf-8 -*-
#
# Copyright (c) 2026 SUNET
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
"""
Tests for the simpler views: landing pages, logout, callbacks,
admin and metrics views, form filling, and document locking.
"""

import json
import time
import uuid
from base64 import b64encode
from datetime import datetime
from decimal import Decimal

import pytest
import requests

from edusign_webapp.config import parse_eid_affiliations, parse_eid_whitelist, parse_log_level
from edusign_webapp.marshal import ResponseSchema
from edusign_webapp.utils import add_attributes_to_session_bankid_freja

invitation_flags = [
    True,  # sendsigned
    'none',  # loa
    False,  # skipfinal
    False,  # ordered
    'Invitation text',  # invitation_text
]


def _csrf_post(client, monkeypatch, url, payload):
    response1 = client.get('/sign/')
    assert response1.status == '200 OK'

    # The transaction must be opened at a path the session cookie matches
    # (SESSION_COOKIE_PATH is /sign); the default fake request at / opens an
    # empty session and clobbers the cookie on exit.
    with client.session_transaction(path='/sign') as sess:
        csrf_token = ResponseSchema().get_csrf_token({}, sess=sess)['csrf_token']
        # read the real stored value, bypassing any previously patched
        # SecureCookieSession.__getitem__ from an earlier call to this helper
        user_key = dict.__getitem__(sess, 'user_key')

    from flask.sessions import SecureCookieSession

    def mock_getitem(self, key):
        if key == 'user_key':
            return user_key
        self.accessed = True
        return super(SecureCookieSession, self).__getitem__(key)

    monkeypatch.setattr(SecureCookieSession, '__getitem__', mock_getitem)

    return client.post(
        url,
        headers={
            'X-Requested-With': 'XMLHttpRequest',
            'Origin': 'https://test.localhost',
            'X-Forwarded-Host': 'test.localhost',
        },
        json={'csrf_token': csrf_token, 'payload': payload},
    )


def _add_document_as_tester_invite(client, doc, owner, tester_email='tester@example.org'):
    """Add a document to the doc store with the session user among the invited."""
    invites = [{'name': 'Tëster Kid', 'email': tester_email, 'ssn': '', 'lang': 'en'}]
    app = client.application
    with app.app_context():
        invitations = app.extensions['doc_store'].add_document(doc, owner, invites, *invitation_flags)
    return invitations


def test_home(client):
    response = client.get('/')
    assert response.status == '200 OK'


def test_home_eid(client):
    response = client.get(f'/home-eid/{uuid.uuid4()}')
    assert response.status == '200 OK'
    assert b'Shibboleth.sso/Login/BankID' in response.data
    assert b'Shibboleth.sso/Login/Freja' in response.data


def _set_banner(client, lang, text):
    with client.application.app_context():
        client.application.extensions['doc_store'].set_setting(f'home-banner-{lang}', text, 'markdown')


def test_home_banner(client):
    # no banner stored: no banner element on either home page
    assert b'id="home-banner"' not in client.get('/').data
    assert b'id="home-banner"' not in client.get(f'/home-eid/{uuid.uuid4()}').data

    # the banner of the page's language, rendered from markdown, on both pages
    _set_banner(client, 'en', 'Maintenance **tonight**')
    _set_banner(client, 'sv', 'Underhåll **ikväll**')
    expected_en = b'<div id="home-banner"><p>Maintenance <strong>tonight</strong></p>\n</div>'
    assert expected_en in client.get('/').data
    assert expected_en in client.get(f'/home-eid/{uuid.uuid4()}').data
    client.set_cookie('lang', 'sv', domain='test.localhost')
    assert '<p>Underhåll <strong>ikväll</strong></p>'.encode() in client.get('/').data
    client.delete_cookie('lang', domain='test.localhost')

    # an empty text removes the banner; the faq page never shows one
    _set_banner(client, 'en', '')
    assert b'id="home-banner"' not in client.get('/').data
    _set_banner(client, 'en', 'Back')
    assert b'id="home-banner"' not in client.get('/faq').data


def test_faq(client):
    response = client.get('/faq')
    assert response.status == '200 OK'


def test_logout(client):
    response = client.get('/sign/logout')
    assert response.status == '302 FOUND'
    assert response.location in ('/', 'http://test.localhost/')


def test_metadata(client):
    response = client.get('/metadata.xml')
    assert response.status == '200 OK'
    assert b'EntityDescriptor' in response.data


def test_index_missing_attributes(app):
    _, app = app
    client = app.test_client()
    response = client.get('/sign/')
    assert response.status == '200 OK'
    assert b'Missing information' in response.data


def test_index_missing_attributes_bankid_org(app):
    _, app = app
    client = app.test_client()
    client.environ_base.update({'HTTP_MD_ORGANIZATIONNAME': 'BankID TEST'})
    response = client.get('/sign/')
    assert response.status == '302 FOUND'


def test_index_missing_display_name(app, environ_base):
    from copy import deepcopy

    _, app = app
    environ = deepcopy(environ_base)
    del environ['HTTP_DISPLAYNAME_20']
    client = app.test_client()
    client.environ_base.update(environ)
    response = client.get('/sign/')
    assert response.status == '200 OK'
    assert b'Missing displayName' in response.data


def test_index_non_whitelisted(app, environ_base):
    from copy import deepcopy

    _, app = app
    environ = deepcopy(environ_base)
    environ['HTTP_EDUPERSONPRINCIPALNAME_20'] = 'dummy-eppn@other.org'
    client = app.test_client()
    client.environ_base.update(environ)
    response = client.get('/sign/')
    assert response.status == '200 OK'


def test_index_using_bankid_redirects_home(client):
    with client.session_transaction(path='/sign') as sess:
        sess['using-bankid'] = True

    response = client.get('/sign/')
    assert response.status == '302 FOUND'


def test_admin_cleanup_empty(client):
    response = client.post('/admin/cleanup')
    assert response.status == '200 OK'
    assert b'Removed 0 documents out of 0' in response.data


def test_admin_cleanup(client, sample_doc_1, sample_owner_1):
    _add_document_as_tester_invite(client, sample_doc_1, sample_owner_1)
    client.application.config['MAX_DOCUMENT_AGE'] = 0

    response = client.post('/admin/cleanup')
    assert response.status == '200 OK'
    assert b'Removed 1 documents out of 1' in response.data


def test_admin_non_whitelisted(client):
    client.environ_base["HTTP_EDUPERSONPRINCIPALNAME_20"] = 'not-an-admin@example.org'

    response = client.post('/admin/cleanup')
    assert response.status == '403 FORBIDDEN'


def test_admin_no_eppn_header(client):
    del client.environ_base["HTTP_EDUPERSONPRINCIPALNAME_20"]

    response = client.post('/admin/cleanup')
    assert response.status == '401 UNAUTHORIZED'


def test_admin_eppn_header_11(client):
    del client.environ_base["HTTP_EDUPERSONPRINCIPALNAME_20"]
    client.environ_base["HTTP_EDUPERSONPRINCIPALNAME_11"] = 'dummy-eppn@example.org'

    response = client.post('/admin/cleanup')
    assert response.status == '200 OK'


def test_admin_id_service_usage(client):
    response = client.get('/admin/get-id-service-usage')
    assert response.status == '200 OK'
    resp_data = json.loads(response.data)
    assert resp_data['payload']['orgs'] == []


def test_admin_dashboard_empty(client):
    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    assert b'Number of documents</td><td>0</td>' in response.data
    assert b'No documents' in response.data
    # the whitelisted institutions show in the usage table with no signatures
    usage = _terse(response.data).split(b'id="id-service-usage"')[1].split(b'</table>')[0]
    for org in (b'sunet.se', b'eduid.se', b'dev.eduid.se'):
        assert b'<td>' + org + b'</td><td>0</td><td>0</td><td>0</td><td>0</td>' in usage
    assert b'over-quota' not in response.data


def test_admin_dashboard_banner_form(client):
    # one textarea per supported language, empty without stored banners, no preview
    terse = _terse(client.get('/admin/dashboard').data)
    assert b'id="home-banner-form"' in terse
    assert b'<textarea id="home-banner-en" name="home-banner-en" rows="4" cols="80"></textarea>' in terse
    assert b'<textarea id="home-banner-sv" name="home-banner-sv" rows="4" cols="80"></textarea>' in terse
    assert b'-preview"' not in terse

    _set_banner(client, 'en', 'Maintenance **tonight**')
    terse = _terse(client.get('/admin/dashboard').data)
    assert b'rows="4" cols="80">Maintenance **tonight**</textarea>' in terse
    assert b'id="home-banner-en-preview"><p>Maintenance <strong>tonight</strong></p>' in terse
    assert b'id="home-banner-sv-preview"' not in terse


def _post_settings(client, data, **headers):
    return client.post('/admin/settings', data=data, headers=headers)


def test_admin_settings_saves_banners(client):
    # a form posted from this site: stored, an empty field clears, redirect to the dashboard
    _set_banner(client, 'sv', 'old')
    response = _post_settings(
        client,
        {'home-banner-en': 'Maintenance\r\n\r\n**tonight**\r\n', 'home-banner-sv': '', 'other': 'x'},
        Referer='http://test.localhost/admin/dashboard',
    )
    assert response.status == '302 FOUND'
    assert response.headers['Location'].endswith('/admin/dashboard')
    with client.application.app_context():
        store = client.application.extensions['doc_store']
        assert store.get_setting('home-banner-en') == {'name': 'home-banner-en', 'value': 'Maintenance\n\n**tonight**', 'type': 'markdown'}
        assert store.get_setting('home-banner-sv')['value'] == ''
        assert store.get_setting('other') is None
    assert b'<p>Maintenance</p>\n\n<p><strong>tonight</strong></p>' in client.get('/').data

    # the Origin header is enough, with a port
    response = _post_settings(client, {'home-banner-en': 'Back'}, Origin='http://test.localhost:8080')
    assert response.status == '302 FOUND'


def test_admin_settings_rejects_cross_site(client):
    # a form posted from another site, or with no origin at all: 403, nothing stored
    for headers in ({'Origin': 'https://evil.example'}, {'Referer': 'https://evil.example/x'}, {}):
        response = _post_settings(client, {'home-banner-en': 'Pwned'}, **headers)
        assert response.status == '403 FORBIDDEN'
    with client.application.app_context():
        assert client.application.extensions['doc_store'].get_setting('home-banner-en') is None


def test_admin_dashboard_whitelists(client):
    # the configured whitelists: SCOPE_WHITELIST as one scope per row, and
    # EID_WHITELIST with customer id and agreement, sorted by scope; an
    # entry without a customer id is whitelisted but not billed; the last
    # column shows the EID_AFFILIATIONS restriction, or "any"
    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    terse = _terse(response.data)
    scopes = terse.split(b'id="scope-whitelist"')[1].split(b'</table>')[0]
    assert scopes.count(b'<tr>') == 2  # the header row and one scope
    assert b'<tr><td>example.org</td></tr>' in scopes
    eid = terse.split(b'id="eid-whitelist"')[1].split(b'</table>')[0]
    assert eid.count(b'<tr>') == 5
    assert b'<td>dev.eduid.se</td><td></td><td></td><td>no</td><td>any</td>' in eid
    assert b'<td>example.org</td><td></td><td></td><td>no</td><td>any</td>' in eid
    assert b'<td>eduid.se</td><td>BB</td><td>ES-021-T</td><td>yes</td><td>faculty, staff</td>' in eid
    assert b'<td>sunet.se</td><td>AA</td><td>ES-020-T</td><td>yes</td><td>any</td>' in eid
    assert eid.index(b'<td>dev.eduid.se') < eid.index(b'<td>eduid.se') < eid.index(b'<td>sunet.se')


def test_admin_dashboard_migration_button(client, tmp_path):
    # with the sqlite backend, the test default, there is nothing to migrate
    response = client.get('/admin/dashboard')
    assert b'migration-button' not in response.data

    # the PostgreSQL and S3 backends configured, and the sqlite database to
    # migrate from present: the test database is a real sqlite file
    config = client.application.config
    config['DOC_METADATA_CLASS_PATH'] = 'edusign_webapp.document.metadata.postgres.PostgresqlMD'
    config['STORAGE_CLASS_PATH'] = 'edusign_webapp.document.storage.s3.S3Storage'
    response = client.get('/admin/dashboard')
    assert b'id="migration-button"' in response.data
    assert b'action="/admin/migrate-to-postgres-and-s3"' in response.data

    # no sqlite file, or a file that is not a sqlite database: no button
    config['SQLITE_MD_DB_PATH'] = str(tmp_path / 'missing.db')
    assert b'migration-button' not in client.get('/admin/dashboard').data
    not_a_db = tmp_path / 'not-a-db'
    not_a_db.write_bytes(b'hello')
    config['SQLITE_MD_DB_PATH'] = str(not_a_db)
    assert b'migration-button' not in client.get('/admin/dashboard').data


def test_admin_dashboard(client, sample_doc_1, sample_owner_1):
    _add_document_as_tester_invite(client, sample_doc_1, sample_owner_1)
    with client.application.test_request_context():
        client.application.extensions['doc_store'].add_signature(
            'bankid', 'Test Org', 'test.pdf', 'owner-eppn@example.org', '199001019876', _now_ms()
        )

    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    assert b'Number of documents</td><td>1</td>' in response.data
    # the document created today shows as a bar of height 180 in the graph
    assert b'id="docs-per-day"' in response.data
    assert b'height="180.0"' in response.data
    # the payable signature shows in the usage table; Test Org is not in
    # EID_WHITELIST, so it has no quota, and its over-quota column shows "-"
    assert b'<td>Test Org</td><td>1</td><td>0</td><td>1</td><td>1</td><td>-</td>' in _terse(response.data)
    # and as the only point of its line in the monthly graph
    assert b'<title>Test Org: 1, ' + datetime.now().strftime('%b %Y').encode() + b'</title>' in response.data
    assert b'>' + datetime.now().strftime('%Y').encode() + b'</text>' in response.data


def test_parse_eid_whitelist():
    parsed = parse_eid_whitelist('AA:ES-020-T:sunet.se, BB : ES-021-T : Eduid.se, Example.org, ')
    assert parsed == {
        'sunet.se': {'customer_id': 'AA', 'agreement': 'ES-020-T'},
        'eduid.se': {'customer_id': 'BB', 'agreement': 'ES-021-T'},
        'example.org': {'customer_id': '', 'agreement': ''},
    }


def test_parse_eid_whitelist_rejects_other_forms():
    # the old per-method quota forms, a missing field, too many fields
    for raw in ('sunet.se:500', 'sunet.se:500:250', 'AA::sunet.se', 'AA:ES-020-T:sunet.se:100'):
        with pytest.raises(ValueError):
            parse_eid_whitelist(raw)


def test_parse_eid_affiliations():
    parsed = parse_eid_affiliations('kth.se:faculty+staff, Umu.se : Employee , sunet.se:member,sunet.se:staff,')
    assert parsed == {'kth.se': {'faculty', 'staff'}, 'umu.se': {'employee'}, 'sunet.se': {'member', 'staff'}}
    assert parse_eid_affiliations('') == {}


def test_parse_eid_affiliations_rejects_other_forms():
    # no affiliations, empty parts, a scope without a dot, too many fields
    for raw in ('kth.se', 'kth.se:', ':staff', 'kth:staff', 'kth.se:staff:x', 'kth.se:staff++'):
        with pytest.raises(ValueError):
            parse_eid_affiliations(raw)


def test_parse_log_level():
    assert parse_log_level('debug') == 'DEBUG'
    assert parse_log_level(' Info ') == 'INFO'
    assert parse_log_level('CRITICAL') == 'CRITICAL'


def test_parse_log_level_rejects_unknown():
    for raw in ('verbose', '', '20', 'WARN'):
        with pytest.raises(ValueError, match='LOG_LEVEL'):
            parse_log_level(raw)


def _terse(data):
    """The usage table cells, without inter-tag whitespace."""
    return b''.join(line.strip() for line in data.split(b'\n'))


def _now_ms():
    return int(time.time() * 1000)


def _add_signatures(client, org, sig_type, number, timestamp=None):
    if timestamp is None:
        timestamp = _now_ms()
    with client.application.test_request_context():
        for i in range(number):
            client.application.extensions['doc_store'].add_signature(
                sig_type, org, 'test.pdf', f'owner-eppn@{org}', '199001019876', timestamp + i
            )


def test_admin_dashboard_within_quota(client):
    # sunet.se is billed, and the test quota of 3 is joint for both methods
    _add_signatures(client, 'sunet.se', 'bankid', 2)
    _add_signatures(client, 'sunet.se', 'freja', 1)

    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    assert b'<td>sunet.se</td><td>2</td><td>1</td><td>3</td><td>3</td><td>0</td>' in _terse(response.data)
    assert b'over-quota' not in response.data


def test_admin_dashboard_over_quota(client):
    # 3 BankID and 2 Freja+ uses against the joint quota of 3: the
    # within-quota column stays at the quota, the excess goes in the
    # highlighted over-quota column
    _add_signatures(client, 'sunet.se', 'bankid', 3)
    _add_signatures(client, 'sunet.se', 'freja', 2)

    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    assert (
        b'<td>sunet.se</td><td>3</td><td>2</td><td>5</td><td>3</td>'
        b'<td class="over-quota" style="color: #a00; font-weight: bold;">2</td>' in _terse(response.data)
    )


def test_admin_dashboard_whitelisted_without_billing(client):
    # dev.eduid.se is a bare scope: no customer id, so no quota
    _add_signatures(client, 'dev.eduid.se', 'bankid', 5)

    response = client.get('/admin/dashboard')
    assert b'<td>dev.eduid.se</td><td>5</td><td>0</td><td>5</td><td>5</td><td>-</td>' in _terse(response.data)
    assert b'over-quota' not in response.data


def test_admin_dashboard_current_month_only(client):
    # 1752000000000 is 2025-07-08: a paid-for month. The table counts the
    # current month only; the graph keeps a point per month since then.
    _add_signatures(client, 'sunet.se', 'bankid', 4, timestamp=1752000000000)
    _add_signatures(client, 'sunet.se', 'freja', 1)

    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    assert b'<td>sunet.se</td><td>0</td><td>1</td><td>1</td><td>1</td><td>0</td>' in _terse(response.data)
    assert b'id="eid-per-month"' in response.data
    # years only on the horizontal axis: under the first month, and under
    # each January
    assert b'class="x-label" x="70" y="226" font-size="10" text-anchor="middle" fill="#455">2025</text>' in response.data
    assert b'>2026</text>' in response.data
    assert b'>2025-07</text>' not in response.data
    # the month and year are in the point's hover
    assert b'<title>sunet.se: 4, Jul 2025</title>' in response.data
    assert b'<title>sunet.se: 1, ' + datetime.now().strftime('%b %Y').encode() + b'</title>' in response.data
    # the months in between are present with no uses
    assert b'<title>sunet.se: 0, ' in response.data
    # vertical axis: a maximum of 4 gives ticks 0 to 4, step 1, and the
    # top tick is the top of the scale, so the maximum sits at y=30
    assert response.data.count(b'class="y-tick"') == 5
    assert b'>4</text>' in response.data
    assert b'cy="30.0"' in response.data
    # one line per institution in the whitelist, even without uses
    assert response.data.count(b'class="eid-series"') == 4
    assert b'<title>eduid.se</title>' in response.data
    # the report dialog offers the years from the earliest row to now, and
    # preselects the previous month
    now = datetime.now()
    prev = datetime(now.year - 1, 12, 1) if now.month == 1 else datetime(now.year, now.month - 1, 1)
    assert b'action="/admin/eid-signatures-report"' in response.data
    assert b'eid-signatures-report-to-nextcloud' not in response.data
    assert b'<option value="2025"' in response.data
    assert (b'<option value="%d" selected>' % prev.year) in response.data
    assert (b'<option value="%d" selected>%s</option>' % (prev.month, prev.strftime('%B').encode())) in response.data


def test_admin_dashboard_nextcloud_button(client):
    client.application.config['NEXTCLOUD_URL'] = 'https://cloud.example.se'

    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    assert b'formmethod="post" formaction="/admin/eid-signatures-report-to-nextcloud"' in response.data
    assert b'Send to Nextcloud' in response.data


def test_admin_dashboard_previous_month(client):
    now = datetime.now()
    prev = datetime(now.year - 1, 12, 1) if now.month == 1 else datetime(now.year, now.month - 1, 1)
    prev_ms = int(prev.timestamp() * 1000)
    _add_signatures(client, 'sunet.se', 'bankid', 3, timestamp=prev_ms)
    _add_signatures(client, 'sunet.se', 'freja', 1)

    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    terse = _terse(response.data)
    current = terse.split(b'id="id-service-usage"')[1].split(b'</table>')[0]
    previous = terse.split(b'id="id-service-usage-prev"')[1].split(b'</table>')[0]
    assert b'<td>sunet.se</td><td>0</td><td>1</td><td>1</td><td>1</td><td>0</td>' in current
    assert b'<td>sunet.se</td><td>3</td><td>0</td><td>3</td><td>3</td><td>0</td>' in previous
    assert b'(' + prev.strftime('%b %Y').encode() + b')</h2>' in response.data


def test_eid_usage_report(client):
    # 1752000000000 is 2025-07-08. The test config bills sunet.se (AA) and
    # eduid.se (BB) with a joint quota of 3, a base price of 100 and 1.00
    # per extra use. dev.eduid.se is whitelisted without billing and Test
    # Org not at all: no lines. The row from the current month stays out.
    _add_signatures(client, 'sunet.se', 'bankid', 3, timestamp=1752000000000)
    _add_signatures(client, 'sunet.se', 'freja', 2, timestamp=1752000000000)
    _add_signatures(client, 'eduid.se', 'freja', 2, timestamp=1752000000000)
    _add_signatures(client, 'dev.eduid.se', 'bankid', 5, timestamp=1752000000000)
    _add_signatures(client, 'Test Org', 'freja', 1, timestamp=1752000000000)
    _add_signatures(client, 'sunet.se', 'freja', 1)

    response = client.get('/admin/eid-signatures-report?year=2025&month=7')
    assert response.status == '200 OK'
    assert response.headers['Content-Type'] == 'text/plain; charset=utf-8'
    assert response.headers['Content-Disposition'] == 'attachment; filename="eid-usage-2025-07.txt"'
    assert response.data.decode() == (
        f"#DATE:{datetime.now().date().isoformat()}\n"
        "#\n"
        "#Report on eID usage for July 2025\n"
        "#\n"
        "#Customer id;Agreement number;Basis;Cost;Quantity\n"
        "AA;ES-020-T;100;102;2\n"
        "BB;ES-021-T;100;100;0\n"
    )


def test_eid_usage_report_empty_month(client):
    response = client.get('/admin/eid-signatures-report?year=2025&month=1')
    assert response.status == '200 OK'
    assert response.data.decode().splitlines()[4:] == [
        '#Customer id;Agreement number;Basis;Cost;Quantity',
        'AA;ES-020-T;100;100;0',
        'BB;ES-021-T;100;100;0',
    ]


def test_eid_usage_report_rounds_to_whole_sek(client):
    # 2 uses over the quota at 1.25: 102.50, written as 103 (half up).
    client.application.config['EXTRA_EID_COST'] = Decimal('1.25')
    _add_signatures(client, 'sunet.se', 'bankid', 5, timestamp=1752000000000)

    response = client.get('/admin/eid-signatures-report?year=2025&month=7')
    assert response.data.decode().splitlines()[5:] == [
        'AA;ES-020-T;100;103;2',
        'BB;ES-021-T;100;100;0',
    ]


def test_eid_signatures_report_bad_parameters(client):
    for query in ('', '?year=2025', '?month=7', '?year=2025&month=13', '?year=x&month=7'):
        response = client.get('/admin/eid-signatures-report' + query)
        assert response.status == '400 BAD REQUEST', query
        assert b'year and month are required' in response.data


# The report sent to Nextcloud: the WebDAV calls are recorded and answered
# with canned statuses


class _DavResponse:
    def __init__(self, status_code):
        self.status_code = status_code
        self.text = ''


def _nextcloud(client, monkeypatch, statuses, share_token=''):
    client.application.config.update(
        {
            'NEXTCLOUD_URL': 'https://cloud.example.se',
            'NEXTCLOUD_SHARE_TOKEN': share_token,
            'NEXTCLOUD_SHARE_PASSWORD': 'share-pw' if share_token else '',
            'NEXTCLOUD_USER': 'billing',
            'NEXTCLOUD_PASSWORD': 'app-pw',
            'NEXTCLOUD_FOLDER': 'eid-reports',
        }
    )
    calls = []

    def fake_request(method, url, data=None, auth=None, timeout=None):
        calls.append((method, url, data, auth))
        status = statuses[len(calls) - 1]
        if isinstance(status, Exception):
            raise status
        return _DavResponse(status)

    monkeypatch.setattr(requests, 'request', fake_request)
    return calls


_folder_url = 'https://cloud.example.se/remote.php/dav/files/billing/eid-reports'


@pytest.mark.parametrize('mkcol_status', [201, 405])
def test_eid_usage_report_to_nextcloud(client, monkeypatch, mkcol_status):
    _add_signatures(client, 'sunet.se', 'bankid', 5, timestamp=1752000000000)
    calls = _nextcloud(client, monkeypatch, [mkcol_status, 201])

    response = client.post('/admin/eid-signatures-report-to-nextcloud', data={'year': '2025', 'month': '7'})
    assert response.status == '200 OK'
    assert response.data == b'Stored eid-usage-2025-07.txt in the Nextcloud folder eid-reports\n'
    assert [(c[0], c[1], c[3]) for c in calls] == [
        ('MKCOL', _folder_url, ('billing', 'app-pw')),
        ('PUT', _folder_url + '/eid-usage-2025-07.txt', ('billing', 'app-pw')),
    ]
    assert calls[0][2] is None
    assert calls[1][2].decode().splitlines()[2:] == [
        '#Report on eID usage for July 2025',
        '#',
        '#Customer id;Agreement number;Basis;Cost;Quantity',
        'AA;ES-020-T;100;102;2',
        'BB;ES-021-T;100;100;0',
    ]


@pytest.mark.parametrize(
    'statuses, message',
    [
        ([401], b'Nextcloud answered 401 to MKCOL of eid-usage-2025-07.txt'),
        ([405, 507], b'Nextcloud answered 507 to PUT of eid-usage-2025-07.txt'),
        ([requests.ConnectionError('refused')], b'Could not reach Nextcloud: refused'),
    ],
)
def test_eid_usage_report_to_nextcloud_failure(client, monkeypatch, statuses, message):
    calls = _nextcloud(client, monkeypatch, statuses)

    response = client.post('/admin/eid-signatures-report-to-nextcloud', data={'year': '2025', 'month': '7'})
    assert response.status == '502 BAD GATEWAY'
    assert response.data == message
    assert len(calls) == len(statuses)


def test_eid_usage_report_to_nextcloud_share(client, monkeypatch):
    _add_signatures(client, 'sunet.se', 'bankid', 5, timestamp=1752000000000)
    calls = _nextcloud(client, monkeypatch, [201], share_token='9iklasefipuhsiou')

    response = client.post('/admin/eid-signatures-report-to-nextcloud', data={'year': '2025', 'month': '7'})
    assert response.status == '200 OK'
    assert response.data == b'Stored eid-usage-2025-07.txt in the Nextcloud share\n'
    assert [(c[0], c[1], c[3]) for c in calls] == [
        ('PUT', 'https://cloud.example.se/public.php/dav/files/9iklasefipuhsiou/eid-usage-2025-07.txt', ('9iklasefipuhsiou', 'share-pw')),
    ]
    assert calls[0][2].decode().splitlines()[2] == '#Report on eID usage for July 2025'


def test_eid_usage_report_to_nextcloud_share_failure(client, monkeypatch):
    calls = _nextcloud(client, monkeypatch, [403], share_token='9iklasefipuhsiou')

    response = client.post('/admin/eid-signatures-report-to-nextcloud', data={'year': '2025', 'month': '7'})
    assert response.status == '502 BAD GATEWAY'
    assert response.data == b'Nextcloud answered 403 to PUT of eid-usage-2025-07.txt'
    assert len(calls) == 1


def test_eid_usage_report_to_nextcloud_bad_parameters(client, monkeypatch):
    calls = _nextcloud(client, monkeypatch, [])
    for data in ({}, {'year': '2025'}, {'year': '2025', 'month': '13'}):
        response = client.post('/admin/eid-signatures-report-to-nextcloud', data=data)
        assert response.status == '400 BAD REQUEST', data
        assert b'year and month are required' in response.data
    assert calls == []


# The eID login, as the Shibboleth SP presents it to the app


def _b64attr(value):
    return b64encode(f'<Attribute>{value}</Attribute>'.encode('utf-8')).decode('ascii')


_eid_headers = {
    'Personalidentitynumber-20': _b64attr('199001019876'),
    'Displayname-20': _b64attr('Invited Kid'),
    'Shib-Identity-Provider': 'https://bankid',
    'Shib-Authncontext-Class': 'dummy',
    'Md-Organizationname': 'Test Org',
}

# sendsigned, loa, skipfinal, ordered, invitation_text
_eid_invitation_flags = [True, 'none', False, False, 'Invitation text']


def test_eid_login_recorded(client, sample_doc_1, sample_owner_1):
    invites = [{'name': 'Invited Kid', 'email': 'invite0@example.org', 'ssn': '199001019876', 'lang': 'en', 'alloweid': True}]
    app = client.application
    with app.app_context():
        invite_key = app.extensions['doc_store'].add_document(
            sample_doc_1, sample_owner_1, invites, *_eid_invitation_flags
        )[0]['key']

    with app.test_request_context(f'/sign/bankid/{invite_key}', headers=_eid_headers):
        add_attributes_to_session_bankid_freja(invite_key, 'bankid')
        # the login is billed to the scope of the inviter's eppn
        recorded = app.extensions['doc_store'].get_signatures('example.org', 'bankid')

    assert len(recorded) == 1
    assert recorded[0]['owner_eppn'] == ''
    assert recorded[0]['user_eppn'] == ''
    # a TIMESTAMP column: an ISO string from sqlite, a datetime from postgres
    when = recorded[0]['timestamp']
    if isinstance(when, str):
        when = datetime.fromisoformat(when)
    assert abs((datetime.now() - when).total_seconds()) < 60

    response = client.get('/admin/dashboard')
    assert b'<td>example.org</td><td>1</td><td>0</td><td>1</td><td>1</td><td>-</td>' in _terse(response.data)


def test_eid_login_recorded_scope_lowercased(client, sample_doc_1):
    # an IdP may send the inviter's eppn scope in mixed case; the use is
    # recorded under the lowercased scope, as EID_WHITELIST has it
    owner = {'name': 'owner', 'email': 'owner@sunet.se', 'eppn': 'owner-eppn@SUNET.se', 'lang': 'en'}
    invites = [{'name': 'Invited Kid', 'email': 'invite0@example.org', 'ssn': '199001019876', 'lang': 'en', 'alloweid': True}]
    app = client.application
    with app.app_context():
        invite_key = app.extensions['doc_store'].add_document(sample_doc_1, owner, invites, *_eid_invitation_flags)[0][
            'key'
        ]

    with app.test_request_context(f'/sign/bankid/{invite_key}', headers=_eid_headers):
        add_attributes_to_session_bankid_freja(invite_key, 'bankid')
        assert len(app.extensions['doc_store'].get_signatures('sunet.se', 'bankid')) == 1
        assert app.extensions['doc_store'].get_signatures('SUNET.se', 'bankid') == []


def test_has_signature(client):
    # identity is the six columns; the app leaves doc_name and the eppns empty
    _add_signatures(client, 'sunet.se', 'bankid', 1)
    with client.application.test_request_context():
        store = client.application.extensions['doc_store']
        stored = store.get_all_signatures()[0]
        assert store.has_signature(stored)
        assert not store.has_signature({**stored, 'organization': 'eduid.se'})
        assert not store.has_signature({**stored, 'type': 'freja'})
        assert not store.has_signature({**stored, 'timestamp': datetime(2025, 7, 8)})


def test_admin_dashboard_integer_timestamp(client):
    # a sqlite database from version152 holds the timestamp as an integer,
    # milliseconds since the epoch; the dashboard must still count the row
    with client.application.test_request_context():
        client.application.extensions['doc_store'].add_signature_raw(
            {
                'type': 'bankid',
                'organization': 'sunet.se',
                'doc_name': '',
                'owner_eppn': '',
                'user_eppn': '',
                'timestamp': _now_ms(),
            }
        )

    response = client.get('/admin/dashboard')
    assert response.status == '200 OK'
    assert b'<td>sunet.se</td><td>1</td><td>0</td><td>1</td><td>1</td><td>0</td>' in _terse(response.data)


def test_metrics(client, sample_doc_1, sample_owner_1):
    _add_document_as_tester_invite(client, sample_doc_1, sample_owner_1)

    response = client.get('/sign/metrics')
    assert response.status == '200 OK'
    assert b'Number of documents: 1' in response.data


def test_callback_get_redirects(client):
    response = client.get('/sign/callback')
    assert response.status == '302 FOUND'


def test_callback_post(client):
    response = client.post(
        '/sign/callback',
        data={
            'EidSignResponse': b64encode(b'Dummy Sign Response').decode('ascii'),
            'RelayState': str(uuid.uuid4()),
        },
    )
    assert response.status == '200 OK'
    assert b'sign-response' in response.data


def test_callback_post_missing_data(client):
    response = client.post('/sign/callback', data={})
    assert response.status == '400 BAD REQUEST'


def test_callback_post_invalid_data(client):
    response = client.post(
        '/sign/callback',
        data={'EidSignResponse': 'ñot-b64!!', 'RelayState': str(uuid.uuid4())},
    )
    assert response.status == '400 BAD REQUEST'


def test_callback_eid_get_redirects(client):
    invite_key = str(uuid.uuid4())
    with client.session_transaction(path='/sign') as sess:
        sess['using-freja'] = True
        sess['using-bankid'] = False

    response = client.get(f'/sign/callback-eid/{invite_key}')
    assert response.status == '302 FOUND'
    assert f'/sign/freja/{invite_key}' in response.location

    with client.session_transaction(path='/sign') as sess:
        sess['using-freja'] = False
        sess['using-bankid'] = True

    response = client.get(f'/sign/callback-eid/{invite_key}')
    assert response.status == '302 FOUND'
    assert f'/sign/bankid/{invite_key}' in response.location


def test_callback_eid_post(client):
    response = client.post(
        f'/sign/callback-eid/{uuid.uuid4()}',
        data={
            'EidSignResponse': b64encode(b'Dummy Sign Response').decode('ascii'),
            'RelayState': str(uuid.uuid4()),
        },
    )
    assert response.status == '200 OK'


def test_test_api_callback(app):
    _, app = app
    client = app.test_client()

    app.config['DEBUG'] = False
    response = client.post('/test-api-callback', data={'EidSignResponse': 'x', 'RelayState': 'y'})
    assert response.status == '404 NOT FOUND'

    app.config['DEBUG'] = True
    response = client.post('/test-api-callback', data={'EidSignResponse': 'x', 'RelayState': 'y'})
    if app.config['ENVIRONMENT'] in ('development', 'e2e'):
        assert response.status == '200 OK'
        assert response.data == b'OK'
    else:
        assert response.status == '404 NOT FOUND'


def test_emails_view(app):
    _, app = app
    client = app.test_client()

    response = client.get('/sign/emails')
    assert response.status == '404 NOT FOUND'

    app.config['ENVIRONMENT'] = 'e2e'
    app.extensions['email_msgs'] = {'messages': [{'message': 'dummy message'}]}
    response = client.get('/sign/emails')
    assert response.status == '200 OK'
    resp_data = json.loads(response.data)
    assert resp_data['payload']['messages'] == [{'message': 'dummy message'}]
    assert app.extensions['email_msgs'] == {}


def test_receive_sign_request(app):
    _, app = app
    client = app.test_client()

    if app.config['ENVIRONMENT'].startswith('pro'):
        response = client.get('/sign/receive-sign-request')
        assert response.status == '404 NOT FOUND'
    else:
        response = client.get('/sign/receive-sign-request')
        assert response.status == '200 OK'

        response = client.post(
            '/sign/receive-sign-request',
            data={'Binding': 'dummy', 'RelayState': 'dummy', 'EidSignResponse': 'dummy'},
        )
        assert response.status == '200 OK'
        resp_data = json.loads(response.data)
        assert resp_data['message'] == 'OK'


def test_config_eid_no_session(client):
    response = client.get(f'/sign/config-eid/{uuid.uuid4()}')
    assert response.status == '403 FORBIDDEN'


def test_update_form(client, monkeypatch, sample_form_1):
    fields = [{'name': 'Given Name Text Box', 'value': 'Tester'}]
    response = _csrf_post(
        client,
        monkeypatch,
        '/sign/update-form',
        {'document': sample_form_1['pdf'], 'form_fields': fields},
    )
    assert response.status == '200 OK'
    resp_data = json.loads(response.data)
    assert not resp_data.get('error', False)
    assert len(resp_data['payload']['document']) > 0


def test_update_form_error(client, monkeypatch):
    fields = [{'name': 'Some Field', 'value': 'Some value'}]
    response = _csrf_post(
        client,
        monkeypatch,
        '/sign/update-form',
        {'document': b64encode(b'not a pdf').decode('ascii'), 'form_fields': fields},
    )
    assert response.status == '200 OK'
    resp_data = json.loads(response.data)
    assert resp_data['error']


def test_lock_and_unlock_document(client, monkeypatch, sample_doc_1, sample_owner_1):
    _add_document_as_tester_invite(client, sample_doc_1, sample_owner_1)

    response = _csrf_post(client, monkeypatch, '/sign/lock-doc', {'key': sample_doc_1['key']})
    assert response.status == '200 OK'
    resp_data = json.loads(response.data)
    assert not resp_data.get('error', False)

    response = _csrf_post(client, monkeypatch, '/sign/unlock-doc', {'key': sample_doc_1['key']})
    assert response.status == '200 OK'
    resp_data = json.loads(response.data)
    assert not resp_data.get('error', False)


def test_delegate_invitation(client, monkeypatch, sample_doc_1, sample_owner_1):
    invitations = _add_document_as_tester_invite(client, sample_doc_1, sample_owner_1)
    invite_key = invitations[0]['key']

    response = _csrf_post(
        client,
        monkeypatch,
        '/sign/delegate-invitation',
        {
            'invite_key': invite_key,
            'document_key': sample_doc_1['key'],
            'name': 'Delegated Person',
            'email': 'delegated@example.org',
            'lang': 'en',
            'ssn': '',
        },
    )
    assert response.status == '200 OK'
    resp_data = json.loads(response.data)
    assert not resp_data.get('error', False)
