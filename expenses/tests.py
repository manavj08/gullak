"""
Group expense splitting inside a shared account. The point being defended
here is separation: this ledger records who owes whom and never moves the
group's pooled savings or anyone's contribution.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from social import services as social_services
from wallet.models import Account, AccountCategory
from wallet.services import contribute_to_shared_account

from . import services
from .models import ExpenseEntry, ExpenseSplitType, Settlement, SettlementStatus

User = get_user_model()


def make_user(email, upi_id=''):
    user = User.objects.create_user(username=email.split('@')[0], email=email, password='StrongPass123!')
    user.set_mpin('1234')
    if upi_id:
        user.upi_id = upi_id
    user.save(update_fields=['mpin_hash', 'upi_id'])
    return user


class GroupExpenseTests(TestCase):
    def setUp(self):
        self.alice = make_user('alice@example.com', upi_id='alice@okhdfc')
        self.bob = make_user('bob@example.com')
        self.today = timezone.localdate().isoformat()

        self.alice_account = Account.objects.create(
            user=self.alice, name='UPI', category=AccountCategory.DAILY_TRANSACTION,
            unblock_balance=Decimal('5000.00'), block_balance=Decimal('0.00'),
        )
        self.group_account = social_services.create_shared_group_account(
            creator=self.alice, name='Flat 302', occasion_name='Rent pot',
        )
        invite = social_services.send_invite(
            inviter=self.alice, invited_username='bob', account=self.group_account,
        )
        social_services.respond_to_invite(user=self.bob, invite=invite, accept=True)
        self.login(self.alice)

    def login(self, user):
        self.client.force_login(user)
        session = self.client.session
        session['gullak_unlocked'] = True
        session.save()

    def test_logging_an_expense_never_touches_the_pooled_savings(self):
        contribute_to_shared_account(
            user=self.alice, from_account=self.alice_account,
            shared_account=self.group_account, amount=Decimal('2000.00'),
        )
        self.group_account.refresh_from_db()
        pooled_before = self.group_account.block_balance

        self.client.post(reverse('expenses:group_expenses', args=[self.group_account.pk]), {
            'description': 'Groceries', 'amount': '900.00', 'paid_by': self.alice.id,
            'category': 'food', 'expense_date': self.today, 'split_type': ExpenseSplitType.EQUAL,
            'participants': [self.alice.id, self.bob.id],
        })
        self.group_account.refresh_from_db()
        self.assertEqual(self.group_account.block_balance, pooled_before)
        self.assertTrue(ExpenseEntry.objects.filter(account=self.group_account).exists())

    def test_an_equal_split_sums_exactly_to_the_expense(self):
        self.client.post(reverse('expenses:group_expenses', args=[self.group_account.pk]), {
            'description': 'Dinner', 'amount': '100.00', 'paid_by': self.alice.id,
            'category': 'food', 'expense_date': self.today, 'split_type': ExpenseSplitType.EQUAL,
            'participants': [self.alice.id, self.bob.id],
        })
        expense = ExpenseEntry.objects.get(account=self.group_account)
        self.assertEqual(sum(share.share_amount for share in expense.shares.all()), Decimal('100.00'))

    def test_exact_amounts_that_do_not_add_up_are_refused(self):
        self.client.post(reverse('expenses:group_expenses', args=[self.group_account.pk]), {
            'description': 'Dinner', 'amount': '100.00', 'paid_by': self.alice.id,
            'category': 'food', 'expense_date': self.today, 'split_type': ExpenseSplitType.EXACT,
            'participants': [self.alice.id, self.bob.id],
            f'exact_{self.alice.id}': '60.00', f'exact_{self.bob.id}': '30.00',
        })
        self.assertFalse(ExpenseEntry.objects.filter(account=self.group_account).exists())

    def test_settling_up_names_the_payer_and_the_amount(self):
        services.log_expense(
            account=self.group_account, created_by=self.alice, paid_by_id=self.alice.id,
            description='Dinner', amount=Decimal('900.00'), category='food',
            split_type=ExpenseSplitType.EQUAL, expense_date=self.today, note='',
            participant_ids=[self.alice.id, self.bob.id],
        )
        self.client.post(reverse('expenses:generate_settlements', args=[self.group_account.pk]))
        settlement = Settlement.objects.get(account=self.group_account)
        self.assertEqual(settlement.payer, self.bob)
        self.assertEqual(settlement.payee, self.alice)
        self.assertEqual(settlement.amount, Decimal('450.00'))
        self.assertIn('upi://pay?pa=alice@okhdfc', settlement.upi_link)

    def test_only_the_person_owed_can_confirm_the_money_arrived(self):
        services.log_expense(
            account=self.group_account, created_by=self.alice, paid_by_id=self.alice.id,
            description='Dinner', amount=Decimal('900.00'), category='food',
            split_type=ExpenseSplitType.EQUAL, expense_date=self.today, note='',
            participant_ids=[self.alice.id, self.bob.id],
        )
        services.generate_settlements(account=self.group_account)
        settlement = Settlement.objects.get(account=self.group_account)

        self.login(self.bob)
        self.client.post(reverse('expenses:mark_paid', args=[self.group_account.pk, settlement.pk]))
        settlement.refresh_from_db()
        self.assertEqual(settlement.status, SettlementStatus.PENDING)

        self.login(self.alice)
        self.client.post(reverse('expenses:mark_paid', args=[self.group_account.pk, settlement.pk]))
        settlement.refresh_from_db()
        self.assertEqual(settlement.status, SettlementStatus.PAID)

    def test_a_confirmed_payment_is_not_asked_for_again(self):
        services.log_expense(
            account=self.group_account, created_by=self.alice, paid_by_id=self.alice.id,
            description='Dinner', amount=Decimal('900.00'), category='food',
            split_type=ExpenseSplitType.EQUAL, expense_date=self.today, note='',
            participant_ids=[self.alice.id, self.bob.id],
        )
        services.generate_settlements(account=self.group_account)
        settlement = Settlement.objects.get(account=self.group_account)
        services.mark_settlement_paid(settlement=settlement, requesting_user=self.alice)

        self.client.post(reverse('expenses:generate_settlements', args=[self.group_account.pk]))
        self.assertFalse(
            Settlement.objects.filter(account=self.group_account, status=SettlementStatus.PENDING).exists()
        )

    def test_expense_splitting_is_not_offered_on_a_two_person_account(self):
        pair = social_services.create_shared_pair_account(creator=self.alice, name='Us two')
        self.assertEqual(
            self.client.get(reverse('expenses:group_expenses', args=[pair.pk])).status_code, 404
        )

    def test_someone_outside_the_group_cannot_see_its_expenses(self):
        outsider = make_user('carol@example.com')
        self.login(outsider)
        self.assertEqual(
            self.client.get(reverse('expenses:group_expenses', args=[self.group_account.pk])).status_code, 404
        )
