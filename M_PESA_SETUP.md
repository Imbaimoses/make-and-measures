# Safaricom M-Pesa STK Push setup

The sales screen can send a Daraja STK Push and waits for Safaricom's callback before marking an M-Pesa sale as paid. The checkout does not mark a prompt as paid, and a failed payment releases the reserved shoe stock. Cash sales remain immediate.

## What an administrator needs

1. A Daraja developer account and an app created in the Safaricom developer portal.
2. The app's Consumer Key and Consumer Secret.
3. The business Shortcode, the Till number, and the Lipa Na M-Pesa Passkey issued for the shortcode. For Till STK Push, Daraja uses the Shortcode as `BusinessShortCode` and the Till number as `PartyB`; enter both separately.
4. A public HTTPS address for the Django site. Safaricom cannot send a callback to `localhost` or a private computer address.
5. Confirmation whether the business shortcode is a PayBill or Till. PayBill uses `CustomerPayBillOnline`; Till uses `CustomerBuyGoodsOnline`.

Daraja account and API information is available from the [Safaricom Daraja developer portal](https://developer.safaricom.co.ke/). Start with sandbox credentials and a sandbox shortcode; use production credentials only after the business has completed Safaricom's go-live process.

## Configure the local `.env`

The project already loads `.env` from its root and ignores that file in Git. Add these setting names there. Keep the actual credential values private; do not commit them or paste them into chat.

```text
MPESA_ENVIRONMENT=sandbox
MPESA_CONSUMER_KEY=
MPESA_CONSUMER_SECRET=
MPESA_SHORTCODE=
MPESA_TILL_NUMBER=
MPESA_PASSKEY=
MPESA_TRANSACTION_TYPE=CustomerBuyGoodsOnline
MPESA_ACCOUNT_REFERENCE=MakeMeasures
MPESA_TRANSACTION_DESCRIPTION=Shoe Sale
MPESA_CALLBACK_TOKEN=
MPESA_CALLBACK_URL=
```

Generate a random callback token with at least 32 characters. Set `MPESA_CALLBACK_URL` to the exact public HTTPS callback path, including that token:

```text
https://your-public-domain.example/payments/mpesa/callback/YOUR_RANDOM_TOKEN/
```

Replace the example domain and token with the real values, and use the same token in both settings. Do not make this callback reachable over plain HTTP. Restart Django after changing `.env`.

## Go live

Keep `MPESA_ENVIRONMENT=sandbox` while using sandbox keys and a sandbox shortcode. To accept real money, the business must receive production Daraja credentials and shortcode approval from Safaricom, deploy the site at its public HTTPS address, then set `MPESA_ENVIRONMENT=production` and update all sandbox values to their production equivalents. The app will hide the M-Pesa option until the required settings and callback route are configured.

This integration records the Safaricom receipt from the server callback. It does not ask the partner to type a receipt number or mark an M-Pesa prompt as paid manually.
