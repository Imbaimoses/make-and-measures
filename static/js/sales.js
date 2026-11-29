document.addEventListener("DOMContentLoaded", () => {
    const mpesaFields = document.querySelector("[data-mpesa-field]");
    const phone = mpesaFields?.querySelector('input[name="customer_phone"]');
    const consent = mpesaFields?.querySelector('input[name="mpesa_consent"]');
    const cashConfirmation = document.querySelector('[data-cash-confirmation] input[name="cash_received"]');
    const cashConfirmationLabel = document.querySelector("[data-cash-confirmation]");
    const cashSubmit = document.querySelector("[data-cash-submit]");
    const mpesaSubmit = document.querySelector("[data-mpesa-submit]");
    const choices = document.querySelectorAll('input[name="payment_method"]');

    if (!choices.length) return;

    const updatePaymentFields = () => {
        const isMpesa = document.querySelector('input[name="payment_method"]:checked')?.value === "MPESA";
        if (mpesaFields) mpesaFields.hidden = !isMpesa;
        if (cashConfirmationLabel) cashConfirmationLabel.hidden = isMpesa;
        if (phone) phone.required = isMpesa;
        if (consent) consent.required = isMpesa;
        if (cashConfirmation) cashConfirmation.required = !isMpesa;
        if (cashSubmit) cashSubmit.hidden = isMpesa;
        if (mpesaSubmit) mpesaSubmit.hidden = !isMpesa;
        if (!isMpesa && phone) phone.value = "";
        if (!isMpesa && consent) consent.checked = false;
        if (isMpesa && cashConfirmation) cashConfirmation.checked = false;
    };

    choices.forEach((choice) => choice.addEventListener("change", updatePaymentFields));
    updatePaymentFields();
});
