from aiogram.fsm.state import State, StatesGroup


class BuyStarsState(StatesGroup):
    choosing_amount = State()
    entering_custom_amount = State()
    entering_username = State()
    choosing_payment = State()
    waiting_direct_receipt = State()


class BuyPremiumState(StatesGroup):
    choosing_plan = State()
    entering_username = State()
    choosing_payment = State()
    waiting_direct_receipt = State()


class TopupState(StatesGroup):
    choosing_amount = State()
    entering_custom_amount = State()
    waiting_receipt = State()


class AdminState(StatesGroup):
    editing_setting = State()
    waiting_broadcast = State()
    finding_user = State()
    adjusting_balance = State()
