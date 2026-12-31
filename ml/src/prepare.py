"""Pipeline step 1: map Banking77 intents to bank teams. Runs locally and in SageMaker."""
import argparse
import os

import pandas as pd

TEAM_INTENTS = {
    "fraud_security": """compromised_card lost_or_stolen_card lost_or_stolen_phone
        card_payment_not_recognised cash_withdrawal_not_recognised
        direct_debit_payment_not_recognised""",
    "card_services": """activate_my_card card_about_to_expire card_acceptance card_arrival
        card_delivery_estimate card_linking card_not_working card_swallowed change_pin
        contactless_not_working declined_card_payment disposable_card_limits
        get_disposable_virtual_card get_physical_card getting_spare_card getting_virtual_card
        order_physical_card pending_card_payment pin_blocked reverted_card_payment?
        supported_cards_and_currencies virtual_card_not_working visa_or_mastercard""",
    "transfers_topups": """automatic_top_up beneficiary_not_allowed cancel_transfer
        declined_transfer failed_transfer pending_top_up pending_transfer receiving_money
        top_up_by_cash_or_cheque top_up_failed top_up_limits top_up_reverted topping_up_by_card
        transfer_into_account transfer_not_received_by_recipient transfer_timing verify_top_up
        balance_not_updated_after_bank_transfer balance_not_updated_after_cheque_or_cash_deposit""",
    "cash_atm": """atm_support declined_cash_withdrawal pending_cash_withdrawal
        wrong_amount_of_cash_received wrong_exchange_rate_for_cash_withdrawal""",
    "fees_refunds": """Refund_not_showing_up card_payment_fee_charged
        card_payment_wrong_exchange_rate cash_withdrawal_charge exchange_charge exchange_rate
        exchange_via_app extra_charge_on_statement fiat_currency_support request_refund
        top_up_by_bank_transfer_charge top_up_by_card_charge transaction_charged_twice
        transfer_fee_charged""",
    "accounts_identity": """age_limit apple_pay_or_google_pay country_support
        edit_personal_details passcode_forgotten terminate_account unable_to_verify_identity
        verify_my_identity verify_source_of_funds why_verify_identity""",
}
INTENT_TO_TEAM = {i: team for team, intents in TEAM_INTENTS.items() for i in intents.split()}


def to_teams(frame):
    unknown = set(frame["category"]) - set(INTENT_TO_TEAM)
    if unknown:
        raise ValueError(f"Intents without a team: {sorted(unknown)}")
    out = pd.DataFrame(
        {"text": frame["text"].str.strip(), "team": frame["category"].map(INTENT_TO_TEAM)}
    )
    return out[out["text"] != ""].drop_duplicates()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="/opt/ml/processing/input")
    parser.add_argument("--output", default="/opt/ml/processing/output")
    args = parser.parse_args()

    train = to_teams(pd.read_csv(os.path.join(args.input, "train.csv")))
    test = to_teams(pd.read_csv(os.path.join(args.input, "test.csv")))
    # Never score the model on a sentence that it was trained on.
    train = train[~train["text"].str.lower().isin(set(test["text"].str.lower()))]

    for name, frame in (("train", train), ("test", test)):
        folder = os.path.join(args.output, name)
        os.makedirs(folder, exist_ok=True)
        frame.to_csv(os.path.join(folder, f"{name}.csv"), index=False)
        print(name, len(frame), frame["team"].value_counts().to_dict())


if __name__ == "__main__":
    main()
