document.addEventListener("DOMContentLoaded", () => {
    const mpesaFields = document.querySelector("[data-mpesa-field]");
    const phone = mpesaFields?.querySelector('input[name="customer_phone"]');
    const consent = mpesaFields?.querySelector('input[name="mpesa_consent"]');
    const manualFields = document.querySelector("[data-manual-payment-field]");
    const manualReference = manualFields?.querySelector('input[name="manual_reference"]');
    const manualConfirmation = manualFields?.querySelector('input[name="manual_payment_received"]');
    const cashConfirmation = document.querySelector('[data-cash-confirmation] input[name="cash_received"]');
    const cashConfirmationLabel = document.querySelector("[data-cash-confirmation]");
    const cashSubmit = document.querySelector("[data-cash-submit]");
    const manualSubmit = document.querySelector("[data-manual-submit]");
    const mpesaSubmit = document.querySelector("[data-mpesa-submit]");
    const buyGoodsDetails = document.querySelector("[data-buygoods-details]");
    const pochiDetails = document.querySelector("[data-pochi-details]");
    const choices = document.querySelectorAll('input[name="payment_method"]');

    if (!choices.length) return;

    const updatePaymentFields = () => {
        const method = document.querySelector('input[name="payment_method"]:checked')?.value || "CASH";
        const isCash = method === "CASH";
        const isBuyGoods = method === "BUYGOODS";
        const isPochi = method === "POCHI";
        const isManual = isBuyGoods || isPochi;
        const isStk = method === "MPESA";

        if (mpesaFields) mpesaFields.hidden = !isStk;
        if (manualFields) manualFields.hidden = !isManual;
        if (buyGoodsDetails) buyGoodsDetails.hidden = !isBuyGoods;
        if (pochiDetails) pochiDetails.hidden = !isPochi;
        if (cashConfirmationLabel) cashConfirmationLabel.hidden = !isCash;

        if (phone) phone.required = isStk;
        if (consent) consent.required = isStk;
        if (manualReference) manualReference.required = isManual;
        if (manualConfirmation) manualConfirmation.required = isManual;
        if (cashConfirmation) cashConfirmation.required = isCash;

        if (cashSubmit) cashSubmit.hidden = !isCash;
        if (manualSubmit) manualSubmit.hidden = !isManual;
        if (mpesaSubmit) mpesaSubmit.hidden = !isStk;

        if (!isStk && phone) phone.value = "";
        if (!isStk && consent) consent.checked = false;
        if (!isManual && manualReference) manualReference.value = "";
        if (!isManual && manualConfirmation) manualConfirmation.checked = false;
        if (!isCash && cashConfirmation) cashConfirmation.checked = false;
    };

    choices.forEach((choice) => choice.addEventListener("change", updatePaymentFields));
    updatePaymentFields();
});
