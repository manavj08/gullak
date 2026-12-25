"""
V2 tested the money rules through DRF endpoints. The rules did not change,
so these tests check the same guarantees through the pages that replaced
those endpoints: blocking, the emergency unblock, double-submit protection,
and the Gullak's separation from the ordinary transaction list.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from goals.models import Goal

from .models import Account, AccountCategory, Transaction, TransactionType
from .services import get_or_create_gullak

User = get_user_model()


def make_user(email='student@example.com', password='StrongPass123!'):
    user = User.objects.create_user(username=email.split('@')[0], email=email, password=password)
    user.set_mpin('1234')
    user.save(update_fields=['mpin_hash'])
    return user


class WalletPageTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)
        session = self.client.session
        session['gullak_unlocked'] = True
        session.save()
        self.account = Account.objects.create(
            user=self.user, name='UPI', category=AccountCategory.DAILY_TRANSACTION,
            unblock_balance=Decimal('1000.00'), block_balance=Decimal('0.00'),
        )
        self.gullak = get_or_create_gullak(self.user)

    def test_registration_creates_exactly_one_gullak(self):
        self.assertEqual(
            Account.objects.filter(user=self.user, category=AccountCategory.GULLAK).count(), 1
        )

    def test_blocking_moves_money_out_of_the_spendable_balance(self):
        self.client.post(reverse('wallet:gullak_block'), {
            'account': self.account.id, 'amount': '300.00', 'client_request_id': 'req-1',
        })
        self.account.refresh_from_db()
        self.gullak.refresh_from_db()
        self.assertEqual(self.account.unblock_balance, Decimal('700.00'))
        self.assertEqual(self.gullak.unblock_balance, Decimal('300.00'))

    def test_blocking_twice_with_one_request_id_only_counts_once(self):
        payload = {'account': self.account.id, 'amount': '300.00', 'client_request_id': 'req-2'}
        self.client.post(reverse('wallet:gullak_block'), payload)
        self.client.post(reverse('wallet:gullak_block'), payload)
        self.gullak.refresh_from_db()
        self.assertEqual(self.gullak.unblock_balance, Decimal('300.00'))

    def test_cannot_block_more_than_is_there(self):
        self.client.post(reverse('wallet:gullak_block'), {
            'account': self.account.id, 'amount': '5000.00', 'client_request_id': 'req-3',
        })
        self.gullak.refresh_from_db()
        self.assertEqual(self.gullak.unblock_balance, Decimal('0.00'))

    def test_unblocking_past_unallocated_money_reduces_goals_and_says_so(self):
        self.client.post(reverse('wallet:gullak_block'), {
            'account': self.account.id, 'amount': '500.00', 'client_request_id': 'req-4',
        })
        goal = Goal.objects.create(user=self.user, name='Laptop', target_amount=Decimal('5000.00'))
        goal.allocated_amount = Decimal('500.00')
        goal.save(update_fields=['allocated_amount'])

        self.client.post(reverse('wallet:gullak_unblock'), {
            'account': self.account.id, 'amount': '200.00', 'client_request_id': 'req-5',
        })
        goal.refresh_from_db()
        self.assertEqual(goal.allocated_amount, Decimal('300.00'))
        self.assertTrue(self.user.notifications.exists())

    def test_gullak_legs_stay_off_the_transactions_page(self):
        self.client.post(reverse('wallet:gullak_block'), {
            'account': self.account.id, 'amount': '100.00', 'client_request_id': 'req-6',
        })
        response = self.client.get(reverse('wallet:transaction_list'))
        listed = response.context['page_obj'].object_list
        self.assertFalse(any(txn.is_gullak_leg for txn in listed))

    def test_gullak_legs_do_show_on_the_gullak_page(self):
        self.client.post(reverse('wallet:gullak_block'), {
            'account': self.account.id, 'amount': '100.00', 'client_request_id': 'req-7',
        })
        response = self.client.get(reverse('wallet:account_detail', args=[self.gullak.pk]))
        self.assertTrue(any(txn.is_gullak_leg for txn in response.context['transactions']))

    def test_recording_an_expense_reduces_the_account_and_starts_a_streak(self):
        self.client.post(reverse('wallet:transaction_add'), {
            'mode': 'single', 'account': self.account.id, 'type': 'expense',
            'amount': '150.00', 'category': 'food', 'note': 'Chai', 'client_request_id': 'req-8',
        })
        self.account.refresh_from_db()
        self.assertEqual(self.account.unblock_balance, Decimal('850.00'))
        self.assertTrue(self.user.check_ins.exists())

    def test_spending_more_than_the_balance_is_refused(self):
        self.client.post(reverse('wallet:transaction_add'), {
            'mode': 'single', 'account': self.account.id, 'type': 'expense',
            'amount': '9000.00', 'category': 'food', 'client_request_id': 'req-9',
        })
        self.account.refresh_from_db()
        self.assertEqual(self.account.unblock_balance, Decimal('1000.00'))

    def test_transfer_records_both_legs_and_leaves_net_worth_alone(self):
        other = Account.objects.create(
            user=self.user, name='Savings', category=AccountCategory.SAVINGS,
            unblock_balance=Decimal('0.00'), block_balance=Decimal('0.00'),
        )
        self.client.post(reverse('wallet:transaction_add'), {
            'mode': 'transfer', 'from_account': self.account.id, 'to_account': other.id,
            'amount': '400.00', 'client_request_id': 'req-10',
        })
        self.account.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(self.account.unblock_balance, Decimal('600.00'))
        self.assertEqual(other.unblock_balance, Decimal('400.00'))
        self.assertEqual(
            Transaction.objects.filter(user=self.user, type=TransactionType.TRANSFER).count(), 2
        )

    def test_the_gullak_account_cannot_be_archived(self):
        self.client.post(reverse('wallet:account_archive', args=[self.gullak.pk]))
        self.gullak.refresh_from_db()
        self.assertFalse(self.gullak.is_archived)

    def test_csv_export_carries_the_filters_from_the_page(self):
        self.client.post(reverse('wallet:transaction_add'), {
            'mode': 'single', 'account': self.account.id, 'type': 'expense',
            'amount': '75.00', 'category': 'food', 'note': 'Samosa', 'client_request_id': 'req-11',
        })
        response = self.client.get(reverse('wallet:transaction_export'), {'type': 'expense'})
        body = response.content.decode()
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('Date,Type,Category,Amount,Account,Description', body)
        self.assertIn('Samosa', body)

    def test_another_persons_account_is_not_reachable(self):
        stranger = make_user('stranger@example.com')
        theirs = Account.objects.create(
            user=stranger, name='Theirs', category=AccountCategory.SAVINGS,
            unblock_balance=Decimal('10.00'), block_balance=Decimal('0.00'),
        )
        response = self.client.get(reverse('wallet:account_detail', args=[theirs.pk]))
        self.assertEqual(response.status_code, 404)


class MpinGateTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_a_locked_session_is_sent_to_the_unlock_screen(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('wallet:home'))
        self.assertRedirects(response, '/unlock/?next=/home/')

    def test_the_right_mpin_opens_the_app(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('accounts:unlock'), {'mpin': '1234', 'next': '/home/'})
        self.assertRedirects(response, '/home/')

    def test_the_wrong_mpin_does_not(self):
        self.client.force_login(self.user)
        self.client.post(reverse('accounts:unlock'), {'mpin': '9999'})
        self.assertRedirects(self.client.get(reverse('wallet:home')), '/unlock/?next=/home/')

    def test_signing_in_with_a_password_unlocks_the_session(self):
        response = self.client.post(reverse('accounts:login'), {
            'identifier': 'student@example.com', 'password': 'StrongPass123!',
        })
        self.assertRedirects(response, reverse('wallet:home'))
        self.assertEqual(self.client.get(reverse('wallet:home')).status_code, 200)

    def test_signing_in_by_phone_works_too(self):
        self.user.phone = '+919812345678'
        self.user.save(update_fields=['phone'])
        response = self.client.post(reverse('accounts:login'), {
            'identifier': '+919812345678', 'password': 'StrongPass123!',
        })
        self.assertRedirects(response, reverse('wallet:home'))

    def test_signed_out_visitors_are_sent_to_sign_in(self):
        response = self.client.get(reverse('wallet:home'))
        self.assertIn('/login/', response['Location'])
