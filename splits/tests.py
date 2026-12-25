"""
The splits pages: group membership, expense entry in all three split modes,
settlement generation, and the UPI hand-off. The mathematics itself is
covered in test_settlement.py.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import services
from .models import (
    Settlement, SettlementMode, SettlementStatus, SplitExpense, SplitGroup,
    SplitGroupMember, SplitType,
)

User = get_user_model()


def make_user(email, upi_id=''):
    user = User.objects.create_user(username=email.split('@')[0], email=email, password='StrongPass123!')
    user.set_mpin('1234')
    if upi_id:
        user.upi_id = upi_id
    user.save(update_fields=['mpin_hash', 'upi_id'])
    return user


class SplitPageTests(TestCase):
    def setUp(self):
        self.alice = make_user('alice@example.com', upi_id='alice@okhdfc')
        self.bob = make_user('bob@example.com')
        self.today = timezone.localdate().isoformat()
        self.login(self.alice)

    def login(self, user):
        self.client.force_login(user)
        session = self.client.session
        session['gullak_unlocked'] = True
        session.save()

    def _group(self, mode=SettlementMode.GLOBAL):
        group = services.create_group(name='Trip', created_by=self.alice, settlement_mode=mode)
        SplitGroupMember.objects.create(group=group, user=self.bob)
        return group

    def test_creating_a_group_from_the_page_adds_the_named_people(self):
        self.client.post(reverse('splits:group_create'), {
            'name': 'Hostel block C', 'settlement_mode': 'global', 'usernames': 'bob',
        })
        group = SplitGroup.objects.get(name='Hostel block C')
        self.assertEqual(group.members.count(), 2)

    def test_an_unknown_username_stops_the_group_being_created(self):
        self.client.post(reverse('splits:group_create'), {
            'name': 'Ghosts', 'settlement_mode': 'global', 'usernames': 'nobody_here',
        })
        self.assertFalse(SplitGroup.objects.filter(name='Ghosts').exists())

    def test_an_equal_expense_splits_to_the_paisa(self):
        group = self._group()
        self.client.post(reverse('splits:expense_add', args=[group.pk]), {
            'description': 'Dinner', 'amount': '100.00', 'paid_by': self.alice.id,
            'expense_date': self.today, 'split_type': SplitType.EQUAL,
            'participants': [self.alice.id, self.bob.id],
        })
        expense = SplitExpense.objects.get(group=group)
        self.assertEqual(sum(share.share_amount for share in expense.shares.all()), Decimal('100.00'))

    def test_exact_amounts_have_to_add_up(self):
        group = self._group()
        self.client.post(reverse('splits:expense_add', args=[group.pk]), {
            'description': 'Dinner', 'amount': '100.00', 'paid_by': self.alice.id,
            'expense_date': self.today, 'split_type': SplitType.CUSTOM,
            'participants': [self.alice.id, self.bob.id],
            f'exact_{self.alice.id}': '60.00', f'exact_{self.bob.id}': '30.00',
        })
        self.assertFalse(SplitExpense.objects.filter(group=group).exists())

    def test_percentages_have_to_reach_a_hundred(self):
        group = self._group()
        self.client.post(reverse('splits:expense_add', args=[group.pk]), {
            'description': 'Cab', 'amount': '100.00', 'paid_by': self.alice.id,
            'expense_date': self.today, 'split_type': SplitType.PERCENTAGE,
            'participants': [self.alice.id, self.bob.id],
            f'pct_{self.alice.id}': '70', f'pct_{self.bob.id}': '20',
        })
        self.assertFalse(SplitExpense.objects.filter(group=group).exists())

    def test_a_valid_percentage_split_is_recorded_with_its_percentages(self):
        group = self._group()
        self.client.post(reverse('splits:expense_add', args=[group.pk]), {
            'description': 'Cab', 'amount': '100.00', 'paid_by': self.alice.id,
            'expense_date': self.today, 'split_type': SplitType.PERCENTAGE,
            'participants': [self.alice.id, self.bob.id],
            f'pct_{self.alice.id}': '70', f'pct_{self.bob.id}': '30',
        })
        expense = SplitExpense.objects.get(group=group)
        bob_share = expense.shares.get(user=self.bob)
        self.assertEqual(bob_share.share_amount, Decimal('30.00'))
        self.assertEqual(bob_share.percentage, Decimal('30.00'))

    def test_settling_up_produces_the_payment_and_the_payer_sees_a_upi_link(self):
        group = self._group()
        services.create_expense(
            group=group, created_by=self.alice, paid_by_id=self.alice.id, description='Dinner',
            amount=Decimal('900.00'), split_type=SplitType.EQUAL, expense_date=self.today,
            participant_ids=[self.alice.id, self.bob.id],
        )
        self.client.post(reverse('splits:recalculate', args=[group.pk]))
        settlement = Settlement.objects.get(group=group)
        self.assertEqual(settlement.payer, self.bob)
        self.assertEqual(settlement.amount, Decimal('450.00'))

        self.login(self.bob)
        response = self.client.get(reverse('splits:settlements', args=[group.pk]))
        row = response.context['rows'][0]
        self.assertTrue(row['you_pay'])
        self.assertIn('upi://pay?pa=alice@okhdfc', row['upi_link'])
        self.assertTrue(row['qr'].startswith('data:image/png;base64,'))

    def test_only_the_person_owed_can_confirm_a_payment(self):
        group = self._group()
        services.create_expense(
            group=group, created_by=self.alice, paid_by_id=self.alice.id, description='Dinner',
            amount=Decimal('900.00'), split_type=SplitType.EQUAL, expense_date=self.today,
            participant_ids=[self.alice.id, self.bob.id],
        )
        services.generate_settlements(group=group)
        settlement = Settlement.objects.get(group=group)

        self.login(self.bob)  # the payer
        self.client.post(reverse('splits:mark_paid', args=[group.pk, settlement.pk]))
        settlement.refresh_from_db()
        self.assertEqual(settlement.status, SettlementStatus.PENDING)

        self.login(self.alice)  # the payee
        self.client.post(reverse('splits:mark_paid', args=[group.pk, settlement.pk]))
        settlement.refresh_from_db()
        self.assertEqual(settlement.status, SettlementStatus.PAID)

    def test_only_the_creator_can_change_the_settlement_mode(self):
        group = self._group()
        self.login(self.bob)
        self.client.post(reverse('splits:update_settlement_mode', args=[group.pk]), {
            'settlement_mode': SettlementMode.PAIRWISE,
        })
        group.refresh_from_db()
        self.assertEqual(group.settlement_mode, SettlementMode.GLOBAL)

    def test_someone_outside_the_group_cannot_open_it(self):
        group = self._group()
        outsider = make_user('carol@example.com')
        self.login(outsider)
        self.assertEqual(self.client.get(reverse('splits:group_detail', args=[group.pk])).status_code, 404)

    def test_saving_a_bad_upi_id_is_refused(self):
        self.client.post(reverse('splits:settings'), {'upi_id': 'not a upi id'})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.upi_id, 'alice@okhdfc')

    def test_the_calculation_page_explains_where_the_number_came_from(self):
        group = self._group()
        services.create_expense(
            group=group, created_by=self.alice, paid_by_id=self.alice.id, description='Dinner',
            amount=Decimal('900.00'), split_type=SplitType.EQUAL, expense_date=self.today,
            participant_ids=[self.alice.id, self.bob.id],
        )
        services.generate_settlements(group=group)
        settlement = Settlement.objects.get(group=group)
        response = self.client.get(
            reverse('splits:settlement_calculation', args=[group.pk, settlement.pk])
        )
        self.assertContains(response, 'Dinner')
