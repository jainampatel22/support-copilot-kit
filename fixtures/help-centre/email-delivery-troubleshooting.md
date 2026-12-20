---
title: Clients are not receiving invoice emails
area: invoicing
updated: 2025-03-18
---
# Clients are not receiving invoice emails

## Check the activity log

Open the invoice and look at the activity log. It shows when the email was sent, delivered, opened or bounced.

## Bounced emails

If an email bounced, the address is added to the bounce list and later emails to it are blocked. Fix the address on the client record, then remove it from the bounce list under Settings > Email > Bounces and resend.

## Spam folders

Ask the client to check spam and to allow invoices@ledgerly.test. To improve delivery, set up a custom sending domain with SPF and DKIM records under Settings > Email > Sending domain. DNS changes can take up to 48 hours.

## Resending

Click More > Resend on the invoice. Resending does not create a new invoice number.
