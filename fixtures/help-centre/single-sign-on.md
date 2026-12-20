---
title: SAML single sign-on (SSO)
area: security
updated: 2025-02-05
---
# SAML single sign-on (SSO)

SAML SSO is available on the Scale plan.

## Supported identity providers

We support Okta, Microsoft Entra ID (Azure AD), Google Workspace and any provider that supports SAML 2.0.

## Setting up SSO

Go to Settings > Security > Single sign-on. Copy the ACS URL and entity ID into your identity provider, then upload the provider metadata XML. Test the connection before you enforce SSO.

## Enforcing SSO

When SSO is enforced, users must sign in through your identity provider. The Owner can always sign in with a password as a break-glass account.

## Provisioning

SCIM user provisioning is not supported yet. Users are created automatically the first time they sign in with SSO, with the Viewer role.
