In version 1.6.2
----------------

* PostgreSQL backend for document metadata, with a migration view from sqlite
* Do not lock the sqlite db on reads (WAL journaling)
* Migrate the Python environment to uv and upgrade Python dependencies
* Upgrade the frontend JS test environment and fix frontend tests and warnings
* Increase backend and frontend test coverage
* Admin views reachable through Shibboleth, restricted to the eppn's in the new ADMIN_WHITELIST
* Admin dashboard with document metrics, documents created per day, and payable eID signatures
* Per-institution eID signature quotas in EID_WHITELIST (renamed from BANKID_WHITELIST, old name still read)
* eID allowed per invitee in the invitation form, instead of per document
* Monthly eID usage report from the admin dashboard, downloadable or stored in a Nextcloud folder or file drop share
* The migration view also moves document contents from the local filesystem to S3
* Restrict eID invitations to some users of a whitelisted institution by eduPersonScopedAffiliation (new EID_AFFILIATIONS), enforced on create and edit
* Invitation create and edit errors show the backend's message in the frontend
* Admin-edited markdown banner on the anonymous home pages, per language, in a new Settings table (metadata db version 13)
* LOG_LEVEL and LOG_INSTANCE variables for the webapp's log level and log file names
* Remove PDF contents from logs
* Harden access to views keyed by uuid
* Fix SSN field in invite forms and check of user SSN
* Style for the eID buttons
* Assorted fixes: session attributes, missing-key errors in API responses, message strings
* Translations update

In version 1.6.0
----------------

* Fix handling of two eID invitations for the same user on the same document
* Prevent duplicate invitations
* Invitation reminders and invitation edition for eID invitations
* Require MFA for assurance level AL3, and warn when inviting with AL3
* Do not redirect stale eID sessions to seamlessaccess
* No polling for eID signatures
* Fix encoding of non-latin characters in XML document previews
* Update invitation email texts
* Remove PDFs from debug logs

In version 1.5.2
----------------

* Integration with Freja+

In version 1.5.0
----------------

* Integration with BankID

In version 1.4.10
----------------

* Add log entries tracking how many docs are signed and by which organization
* Fix problem with validation of max number of signatures per document
* fix problem with duplicated / dissapearing signatures after signing a signed draft

In version 1.4.9
----------------

* Validate Display Name in invitation form
* PDF forms - flattening and removing encryption dictionaries

In version 1.4.8
----------------

* A few bugfixes
* API for nextcloud app
* MVP integration with BankID (hidden for now)
* Modal to show user SAML attributes
* Fast lane to sign invitations
* Stop polling when app not visible

In version 1.4.3
----------------

* fix bug where signeed drafts were lost

In version 1.4.0:
-----------------

* Add e2e tests
* Keep all signed invitations locally in the browser
* Review of error messages
* Better pagination controls
* Allow sining XML documents
* Invitations in order
* Ability to use 2 different sign service integration API profiles
* Inviter can require LoA levels
* customization of defaults in forms

In version 1.3.0:
-----------------

* validation of signatures
* customization - branding and style
* synthetic testing
* update dependencies - JS and Python
* allow requesting no final signature from inviter when making an invitation
* Redis backend up to date wrt i18n
* limit the number of invitations that can be made for a document (configurable)

In version 1.2.0:
-----------------

* i18n: allow more than 2 languages, add spanish
* i18n: Emails sent in one single language, selected by the user sending the invitations
* do not require givenName or sn in saml authn assertions, and provide clear error message when displayName is missing
* do not allow invitations on the same doument to the same user
* script to migrate metadata from sqlite & local fs to redis and s3
* allow google cloud buckets for the s3 storage backend
* redis backend thoroughly tested and updated
* Update Python dependencies
* Update JS dependencies
* fix bug removing duplicate invitations
* Make sure large documents can be signed and over 20MB are rejected
* Ensure filled PDF/A forms are still PDF/A
* Trigger "invite others to sign" from button instead of from menu item
* Always ask for confirmation when removing documents
* Add download preview button at "preview and accept" stage
* Add SMTP timeout shorter than the gunicorn workers timeout

In version 1.1.1:
-----------------

* Refactor db schema:
  * Remove users table
  * Keep user info along with document info (for inviters) and invitation info (for invited)
  * Add migration for existing data
* Allow users to fill in PDF forms in templates
* Allow users to invite on mail aliases (SAML mailLocalAddress attribute)
* Fix lag between adding a document and it appearing on the UI
* Add a creation timestamp to the representations of the documents
* Warn users when they load a document in excess of the max size
* Identify owner of invitation using eppn rather than mail
* Avoid 500 error when using the new version with an old session
* Updated FAQ
