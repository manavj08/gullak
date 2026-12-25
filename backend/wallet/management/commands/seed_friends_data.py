"""
Seeds the six named demo users (Manav, Eeshan, Pratik, Saanvi, Manya, Saket)
with realistic fictional financial data.

Separate from `seed_demo_data` on purpose: that command owns the two generic
demo@gullak.app accounts, and mixing the two would make either one hard to
reset independently. Run both, or just this one.

    python manage.py seed_friends_data
    python manage.py seed_friends_data --reset     # wipe these six and rebuild

NOTE ON PASSWORDS
-----------------
The requested passwords ("Manav@1" style) are 7 characters. Django's configured
MinimumLengthValidator requires 8, so these are set with set_password(), which
does not run validators — exactly how Django's own createsuperuser --noinput
behaves. Logging in works fine, because login never re-validates strength.
What will NOT work is typing one of these into the Register or Change Password
form, which does validate. Every account here is pre-created, so that only
matters if you demo registration with this particular password shape.
"""
import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction as db_transaction
from django.utils import timezone

from wallet.models import Account, AccountCategory, Transaction
from wallet import services as wallet_services
from goals.models import Goal
from goals import services as goal_services
from streaks import services as streak_services
from social import services as social_services
from splits.models import SettlementMode, SplitType
from splits.services import expenses as split_expense_services
from splits.services import groups as split_group_services
from splits.services import settlement as split_settlement_services

User = get_user_model()

MPIN = '1234'

# The app has no gender field, so "female" here only shapes flavour data
# (names on goals, who pays for what). Nothing is stored on the model.
PEOPLE = [
    {
        'username': 'Manav', 'email': 'manav@gmail.com', 'password': 'Manav@1',
        'phone': '+919820100001', 'upi_id': 'manav@okhdfcbank',
    },
    {
        'username': 'Eeshan', 'email': 'eeshan@gmail.com', 'password': 'Eeshan@1',
        'phone': '+919820100002', 'upi_id': 'eeshan@okaxis',
    },
    {
        'username': 'Pratik', 'email': 'pratik@gmail.com', 'password': 'Pratik@1',
        'phone': '+919820100003', 'upi_id': 'pratik@oksbi',
    },
    {
        'username': 'Saanvi', 'email': 'saanvi@gmail.com', 'password': 'Saanvi@1',
        'phone': '+919820100004', 'upi_id': 'saanvi@okicici',
    },
    {
        'username': 'Manya', 'email': 'manya@gmail.com', 'password': 'Manya@1',
        'phone': '+919820100005', 'upi_id': 'manya@okhdfcbank',
    },
    {
        'username': 'Saket', 'email': 'saket@gmail.com', 'password': 'Saket@1',
        'phone': '+919820100006', 'upi_id': 'saket@ybl',
    },
]

# Per-person financial shape, so the six accounts don't all look identical in a
# side-by-side demo. Amounts are in rupees.
PROFILES = {
    'Manav': {
        'upi': '5200.00', 'cash': '900.00', 'savings': '24000.00',
        'investment': ('ICICI Mutual Fund', 'Mutual Fund', '25000.00', '27400.00'),
        'loan': ('HDFC Credit Card', 'Credit Card', '9200.00', 14),
        # Blocked total must cover this person's goal allocations below —
        # add_funds_to_goal is capped against unallocated Gullak.
        'block_from_savings': '8000.00', 'block_from_upi': '1000.00',
        'goals': [('New Laptop', '65000.00', 150, '6000.00'), ('Emergency Fund', '30000.00', 300, '2500.00')],
    },
    'Eeshan': {
        'upi': '3100.00', 'cash': '450.00', 'savings': '12500.00',
        'investment': ('Zerodha Stocks', 'Stocks', '15000.00', '14200.00'),
        'loan': None,
        'block_from_savings': '3000.00', 'block_from_upi': '400.00',
        'goals': [('Gaming PC Upgrade', '45000.00', 210, '3000.00')],
    },
    'Pratik': {
        'upi': '6800.00', 'cash': '1200.00', 'savings': '31000.00',
        'investment': ('SBI Fixed Deposit', 'Fixed Deposit', '40000.00', '42600.00'),
        'loan': ('Education Loan', 'Education Loan', '85000.00', 45),
        'block_from_savings': '18000.00', 'block_from_upi': '2000.00',
        'goals': [('Bike Down Payment', '40000.00', 120, '7500.00'), ('Semester Fees', '55000.00', 60, '12000.00')],
    },
    'Saanvi': {
        'upi': '4400.00', 'cash': '700.00', 'savings': '19800.00',
        'investment': ('Axis Mutual Fund', 'Mutual Fund', '18000.00', '19900.00'),
        'loan': None,
        'block_from_savings': '12500.00', 'block_from_upi': '1000.00',
        'goals': [('Study Abroad Fund', '150000.00', 330, '9000.00'), ('DSLR Camera', '52000.00', 180, '4000.00')],
    },
    'Manya': {
        'upi': '3900.00', 'cash': '600.00', 'savings': '16400.00',
        'investment': None,
        'loan': ('Axis Credit Card', 'Credit Card', '4300.00', 9),
        'block_from_savings': '8000.00', 'block_from_upi': '800.00',
        'goals': [('Concert Tickets', '12000.00', 45, '3500.00'), ('New Phone', '38000.00', 160, '5000.00')],
    },
    'Saket': {
        'upi': '2600.00', 'cash': '350.00', 'savings': '9200.00',
        'investment': None,
        'loan': None,
        'block_from_savings': '2400.00', 'block_from_upi': '400.00',
        'goals': [('Goa Trip Spending', '18000.00', 75, '2200.00')],
    },
}

SPEND_NOTES = {
    'food': ['Campus canteen', 'Zomato order', 'Chai and samosa', 'Hostel mess top-up', 'Late night Maggi'],
    'transport': ['Auto fare', 'Metro recharge', 'Petrol', 'Ola to station', 'Bus pass'],
    'bills': ['Mobile recharge', 'Electricity bill', 'Wifi bill', 'Netflix share', 'Spotify'],
    'shopping': ['Amazon order', 'Stationery', 'Sneakers', 'Flipkart sale', 'Notebooks'],
    'other': ['Movie tickets', 'Birthday gift', 'Printout charges', 'Gym fee', 'Haircut'],
}


def _backdate(txn: Transaction, day: date, rng: random.Random):
    """
    Transaction.timestamp uses auto_now_add, so it can't be set through the
    normal save() path. For seed data only, backdate it with a raw
    QuerySet.update(), which bypasses auto_now_add. This is what gives the
    Net Worth and Spend-by-Category charts a realistic multi-week shape
    instead of every point landing on the moment the command was run.
    """
    at = timezone.make_aware(
        datetime.combine(day, time(hour=rng.randint(8, 21), minute=rng.randint(0, 59)))
    )
    Transaction.objects.filter(pk=txn.pk).update(timestamp=at)


class Command(BaseCommand):
    help = "Seeds six named demo users (Manav, Eeshan, Pratik, Saanvi, Manya, Saket) with fictional data."

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Delete these six users first, then recreate.')
        parser.add_argument('--days', type=int, default=28, help='Days of transaction history to generate.')

    @db_transaction.atomic
    def handle(self, *args, **options):
        # Fixed seed: re-running produces the same figures, so screenshots and
        # a live demo always agree with each other.
        rng = random.Random(20260820)
        emails = [p['email'] for p in PEOPLE]

        if options['reset']:
            deleted, _ = User.objects.filter(email__in=emails).delete()
            self.stdout.write(self.style.WARNING(f'Reset: removed {deleted} existing rows.'))

        existing = User.objects.filter(email__in=emails).values_list('email', flat=True)
        if existing:
            self.stdout.write(self.style.WARNING(
                f'Already present: {", ".join(existing)}. Use --reset to recreate.'
            ))
            return

        today = date.today()
        users = {}
        accounts = {}

        for person in PEOPLE:
            user = User(
                username=person['username'],
                email=person['email'],
                phone=person['phone'],
                upi_id=person['upi_id'],
            )
            # set_password / set_mpin bypass the strength validators by design —
            # see the module docstring for why that matters here.
            user.set_password(person['password'])
            user.set_mpin(MPIN)
            # These are established accounts, not first-run ones — suppress the
            # setup prompt so it doesn't appear mid-demo.
            user.onboarding_dismissed = True
            user.save()
            users[person['username']] = user
            # The Gullak account is created by the post_save signal.

            accounts[person['username']] = self._build_finances(
                user, PROFILES[person['username']], today, options['days'], rng
            )
            self.stdout.write(f'  built {person["username"]}')

        self._build_shared_account(users, accounts, today)
        self._build_split_group(users, today, rng)

        self.stdout.write(self.style.SUCCESS('\nSix demo users created.\n'))
        self.stdout.write(f'  {"USERNAME":<10}{"EMAIL":<24}{"PASSWORD":<12}MPIN')
        for person in PEOPLE:
            self.stdout.write(
                f'  {person["username"]:<10}{person["email"]:<24}{person["password"]:<12}{MPIN}'
            )
        self.stdout.write(
            '\n  Shared group "Goa Trip Squad" — Manav (admin), Saanvi, Pratik, Manya\n'
            '  Split group  "Flat 302 Expenses" — all six, with expenses and pending settlements\n'
            '  Every user has a UPI ID set, so Pay-via-UPI links and QR codes render.\n'
        )

    # ------------------------------------------------------------------
    def _build_finances(self, user, profile, today, days, rng):
        upi = Account.objects.create(
            user=user, name='PhonePe UPI', category=AccountCategory.DAILY_TRANSACTION,
            account_type='UPI', unblock_balance=Decimal(profile['upi']), block_balance=Decimal('0.00'),
        )
        cash = Account.objects.create(
            user=user, name='Cash Wallet', category=AccountCategory.DAILY_TRANSACTION,
            account_type='Cash', unblock_balance=Decimal(profile['cash']), block_balance=Decimal('0.00'),
        )
        savings = Account.objects.create(
            user=user, name='SBI Savings', category=AccountCategory.SAVINGS,
            account_type='Savings Account', unblock_balance=Decimal(profile['savings']),
            block_balance=Decimal('0.00'),
        )

        if profile['investment']:
            name, kind, principal, current = profile['investment']
            Account.objects.create(
                user=user, name=name, category=AccountCategory.REVENUE_GENERATION,
                account_type=kind, principal=Decimal(principal), current_value=Decimal(current),
            )
        if profile['loan']:
            name, kind, owed, due_in = profile['loan']
            Account.objects.create(
                user=user, name=name, category=AccountCategory.LOAN_DEBT, account_type=kind,
                credit_limit=Decimal('50000.00'), amount_used=Decimal(owed), amount_owed=Decimal(owed),
                due_date=today + timedelta(days=due_in),
            )

        wallet_services.block_funds(user=user, account=savings, amount=Decimal(profile['block_from_savings']))
        wallet_services.block_funds(user=user, account=upi, amount=Decimal(profile['block_from_upi']))

        # Monthly income first, so later expenses have funds to draw on.
        income = wallet_services.create_transaction(
            user=user, account=savings, type_='income', amount=Decimal('12000.00'),
            category='other', note='Monthly allowance',
        )
        _backdate(income, today - timedelta(days=min(days, 26)), rng)

        for offset in range(days, 0, -1):
            day = today - timedelta(days=offset)
            if rng.random() >= 0.8:
                streak_services.record_check_in(user=user, local_date=day, is_manual=True)
                continue

            category = rng.choice(list(SPEND_NOTES))
            amount = Decimal(rng.randint(40, 320))
            account = rng.choice([upi, cash, upi])  # UPI weighted, as in real use
            account.refresh_from_db()
            if amount > account.unblock_balance:
                account = upi
                account.refresh_from_db()
            if amount > account.unblock_balance:
                streak_services.record_check_in(user=user, local_date=day, is_manual=True)
                continue

            txn = wallet_services.create_transaction(
                user=user, account=account, type_='expense', amount=amount,
                category=category, note=rng.choice(SPEND_NOTES[category]),
            )
            _backdate(txn, day, rng)
            streak_services.record_check_in(user=user, local_date=day, had_transaction=True)

        # One unsettled borrow each, so the new settle toggle has something to act on.
        lender = rng.choice(['Rohit', 'Aditi', 'Kabir', 'Nisha', 'Arjun'])
        borrow = wallet_services.create_transaction(
            user=user, account=upi, type_='borrow', amount=Decimal('500.00'),
            category='other', note='Covered my share at dinner', counterparty=lender,
        )
        _backdate(borrow, today - timedelta(days=5), rng)

        borrower = rng.choice(['Ishan', 'Tara', 'Vikram', 'Neha', 'Dev'])
        lend = wallet_services.create_transaction(
            user=user, account=upi, type_='lend', amount=Decimal('300.00'),
            category='other', note='Lent for a cab', counterparty=borrower,
        )
        _backdate(lend, today - timedelta(days=9), rng)

        for goal_name, target, deadline_in, funded in profile['goals']:
            goal = Goal.objects.create(
                user=user, name=goal_name, target_amount=Decimal(target),
                deadline=today + timedelta(days=deadline_in),
            )
            goal_services.add_funds_to_goal(user=user, goal=goal, add_amount=Decimal(funded))

        streak_services.record_check_in(user=user, local_date=today, had_transaction=False, is_manual=True)
        return {'upi': upi, 'cash': cash, 'savings': savings}

    # ------------------------------------------------------------------
    def _build_shared_account(self, users, accounts, today):
        """A pooled group account with a common goal, to demo the aggregate-only
        visibility rule (you see your own contribution; everyone else's is a
        single combined figure)."""
        admin = users['Manav']
        shared = social_services.create_shared_group_account(
            creator=admin, name='Goa Trip Squad', occasion_name='Goa Trip Fund',
            occasion_date=today + timedelta(days=75), reminder_enabled=True,
        )

        for name in ['Saanvi', 'Pratik', 'Manya']:
            invite = social_services.send_invite(inviter=admin, invited_username=name, account=shared)
            social_services.respond_to_invite(user=users[name], invite=invite, accept=True)

        contributions = {'Manav': '4000.00', 'Saanvi': '3000.00', 'Pratik': '3500.00', 'Manya': '2000.00'}
        for name, amount in contributions.items():
            wallet_services.contribute_to_shared_account(
                user=users[name], from_account=accounts[name]['savings'],
                shared_account=shared, amount=Decimal(amount),
            )

        common_goal = Goal.objects.create(
            user=admin, name='Goa Trip (shared)', target_amount=Decimal('40000.00'),
            deadline=today + timedelta(days=75), funding_shared_account_id=shared.id,
        )
        goal_services.add_funds_to_goal(
            user=admin, goal=common_goal, add_amount=Decimal('6000.00'), contributor=admin,
        )
        goal_services.add_funds_to_goal(
            user=admin, goal=common_goal, add_amount=Decimal('3000.00'), contributor=users['Saanvi'],
        )

        # Leaves one pending invite in Saket's notifications, so the
        # accept/decline buttons have something live to act on.
        social_services.send_invite(inviter=admin, invited_username='Saket', account=shared)

    # ------------------------------------------------------------------
    def _build_split_group(self, users, today, rng):
        """A six-person split group with a mix of split types, then generated
        settlements — this is what makes the Settle Up screen non-empty."""
        creator = users['Manav']
        others = [u.id for name, u in users.items() if name != 'Manav']
        group = split_group_services.create_group(
            name='Flat 302 Expenses', created_by=creator,
            settlement_mode=SettlementMode.GLOBAL, member_ids=others,
        )
        everyone = sorted(split_group_services.member_ids(group))

        def add(payer, description, amount, days_ago, participants=None, split_type=SplitType.EQUAL,
                exact=None, percentages=None):
            split_expense_services.create_expense(
                group=group, created_by=users[payer], paid_by_id=users[payer].id,
                description=description, amount=Decimal(amount), split_type=split_type,
                expense_date=today - timedelta(days=days_ago),
                participant_ids=participants or everyone,
                exact_shares=exact, percentages=percentages,
            )

        add('Manav', 'Month rent', '24000.00', 20)
        add('Saanvi', 'Electricity + water', '3600.00', 16)
        add('Pratik', 'Groceries run', '4200.00', 12)
        add('Manya', 'Wifi bill', '1200.00', 9)
        add('Saket', 'Pizza night', '1850.00', 6,
            participants=[users[n].id for n in ['Manav', 'Eeshan', 'Saket', 'Manya']])
        add('Eeshan', 'Cab to airport', '900.00', 3,
            participants=[users[n].id for n in ['Eeshan', 'Pratik', 'Saanvi']])

        # A custom split, so the "Show Calculation" panel has a non-equal case.
        custom_ids = [users[n].id for n in ['Manav', 'Saanvi', 'Pratik']]
        add('Manav', 'Cleaning service', '1500.00', 2, participants=custom_ids,
            split_type=SplitType.CUSTOM,
            exact={custom_ids[0]: Decimal('700.00'),
                   custom_ids[1]: Decimal('500.00'),
                   custom_ids[2]: Decimal('300.00')})

        split_settlement_services.generate_settlements(group=group)

        # A second, smaller group in pairwise mode, so both settlement modes
        # are visible without changing any settings mid-demo.
        trip = split_group_services.create_group(
            name='Weekend Trek', created_by=users['Pratik'],
            settlement_mode=SettlementMode.PAIRWISE,
            member_ids=[users['Eeshan'].id, users['Saket'].id],
        )
        trek_members = sorted(split_group_services.member_ids(trip))
        for payer, desc, amt, ago in [
            ('Pratik', 'Tent rental', '1800.00', 8),
            ('Eeshan', 'Fuel', '2200.00', 7),
            ('Saket', 'Snacks and water', '760.00', 7),
        ]:
            split_expense_services.create_expense(
                group=trip, created_by=users[payer], paid_by_id=users[payer].id,
                description=desc, amount=Decimal(amt), split_type=SplitType.EQUAL,
                expense_date=today - timedelta(days=ago), participant_ids=trek_members,
            )
        split_settlement_services.generate_settlements(group=trip)
