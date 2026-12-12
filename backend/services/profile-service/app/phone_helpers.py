from vora_shared import messages as msg
from vora_shared.responses import error
from vora_shared.validators import phone_numbers_match


def phone_pair_error(primary: str | None, secondary: str | None):
    if phone_numbers_match(primary, secondary):
        return error(msg.PROFILE_MESSAGES["PHONE_NUMBERS_MUST_DIFFER"], 400, field="secondaryPhone")
    return None
