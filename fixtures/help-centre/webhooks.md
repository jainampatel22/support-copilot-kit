---
title: Webhooks
area: developers
updated: 2025-04-08
---
# Webhooks

Webhooks send an HTTP POST to your server when something happens in Ledgerly.

## Events

Available events include invoice.created, invoice.sent, invoice.paid, payment.failed and payment.refunded. You choose which events each endpoint receives.

## Verifying signatures

Every webhook request has a Ledgerly-Signature header. It is an HMAC-SHA256 of the raw request body, signed with your endpoint secret. Reject requests where the signature does not match.

## Retries

If your endpoint does not return a 2xx status within 10 seconds, we retry the delivery up to 8 times over 24 hours with exponential backoff. After the last failed retry, the endpoint is marked as failing and the Owner gets an email.
