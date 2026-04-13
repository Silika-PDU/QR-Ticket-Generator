# QR-Ticket-Generator
Hi, so my idea for this was to create a ticket generator for an event for my university. It asks user for their Name and Student ID and generates a QR code which can be scanned to gain them entry.

The script now also stores the email address in SQLite and can email the QR code ticket.

Each email address can only be registered once, and once a ticket email is sent successfully it will not be sent again for that same email.

To enable email sending, set these environment variables before running:

- `QR_SENDER_EMAIL`
- `QR_SENDER_PASSWORD`

If they are not set, the QR code is still generated and saved locally, and the database insert still works.
