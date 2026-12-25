"""
Goals: what can be promised, what the cap is, and how an emergency unblock
lands on goals. Same rules as V2, checked through the pages.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from wallet.models import Account, AccountCategory
from wallet.services import block_funds, get_or_create_gullak

from . import services
from .models import Goal

User = get_user_model()


def make_user(email='saver@example.com'):
    user = User.objects.create_user(username=email.split('@')[0], email=email, password='StrongPass123!')
    user.set_mpin('1234')
    user.save(update_fields=['mpin_hash'])
    return user


class GoalPageTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)
        session = self.client.session
        session['gullak_unlocked'] = True
        session.save()
        self.account = Account.objects.create(
            user=self.user, name='UPI', category=AccountCategory.DAILY_TRANSACTION,
            unblock_balance=Decimal('5000.00'), block_balance=Decimal('0.00'),
        )
        block_funds(user=self.user, account=self.account, amount=Decimal('2000.00'))
        self.gullak = get_or_create_gullak(self.user)

    def _goal(self, name='Laptop', target='10000.00', days=None):
        return Goal.objects.create(
            user=self.user, name=name, target_amount=Decimal(target),
            deadline=timezone.localdate() + timedelta(days=days) if days else None,
        )

    def test_creating_a_goal_from_the_page(self):
        self.client.post(reverse('goals:list'), {
            'name': 'Headphones', 'target_amount': '4000', 'funding_source': 'personal_gullak',
        })
        self.assertTrue(Goal.objects.filter(user=self.user, name='Headphones').exists())

    def test_money_can_be_promised_up_to_the_gullak_total(self):
        goal = self._goal()
        self.client.post(reverse('goals:add_funds', args=[goal.pk]), {'add_amount': '1500.00'})
        goal.refresh_from_db()
        self.assertEqual(goal.allocated_amount, Decimal('1500.00'))

    def test_promising_more_than_the_gullak_holds_is_refused(self):
        goal = self._goal()
        self.client.post(reverse('goals:add_funds', args=[goal.pk]), {'add_amount': '9000.00'})
        goal.refresh_from_db()
        self.assertEqual(goal.allocated_amount, Decimal('0.00'))

    def test_two_goals_cannot_together_exceed_the_gullak(self):
        first, second = self._goal('One'), self._goal('Two')
        self.client.post(reverse('goals:add_funds', args=[first.pk]), {'add_amount': '1800.00'})
        self.client.post(reverse('goals:add_funds', args=[second.pk]), {'add_amount': '500.00'})
        second.refresh_from_db()
        self.assertEqual(second.allocated_amount, Decimal('0.00'))

    def test_reaching_the_target_marks_the_goal_reached(self):
        goal = self._goal(target='1000.00')
        self.client.post(reverse('goals:add_funds', args=[goal.pk]), {'add_amount': '1000.00'})
        goal.refresh_from_db()
        self.assertTrue(goal.is_achieved)

    def test_removing_a_goal_frees_its_money(self):
        goal = self._goal()
        self.client.post(reverse('goals:add_funds', args=[goal.pk]), {'add_amount': '1000.00'})
        self.client.post(reverse('goals:delete', args=[goal.pk]))
        self.assertFalse(Goal.objects.filter(pk=goal.pk).exists())
        self.assertEqual(services.unallocated_gullak(self.user), Decimal('2000.00'))

    def test_the_split_suggestion_weights_the_more_urgent_goal_higher(self):
        soon = self._goal('Soon', target='5000.00', days=10)
        later = self._goal('Later', target='5000.00', days=100)
        response = self.client.post(reverse('goals:split_suggestion'), {
            'step': 'suggest', 'new_amount': '1000.00',
        })
        by_goal = {row['goal_id']: row['suggested_amount'] for row in response.context['suggestion']}
        self.assertGreater(by_goal[soon.id], by_goal[later.id])

    def test_the_split_suggestion_never_proposes_more_than_is_unallocated(self):
        self._goal('Soon', target='50000.00', days=10)
        response = self.client.post(reverse('goals:split_suggestion'), {
            'step': 'suggest', 'new_amount': '999999.00',
        })
        total = sum(row['suggested_amount'] for row in response.context['suggestion'])
        self.assertLessEqual(total, services.unallocated_gullak(self.user))

    def test_applying_an_edited_split_moves_the_edited_amounts(self):
        goal = self._goal('Soon', target='5000.00', days=10)
        self.client.post(reverse('goals:split_suggestion_apply'), {f'amount_{goal.id}': '250.00'})
        goal.refresh_from_db()
        self.assertEqual(goal.allocated_amount, Decimal('250.00'))

    def test_a_goal_belonging_to_someone_else_cannot_be_funded(self):
        stranger = make_user('stranger@example.com')
        theirs = Goal.objects.create(user=stranger, name='Theirs', target_amount=Decimal('100.00'))
        self.client.post(reverse('goals:add_funds', args=[theirs.pk]), {'add_amount': '50.00'})
        theirs.refresh_from_db()
        self.assertEqual(theirs.allocated_amount, Decimal('0.00'))


class AutomaticDeductionTests(TestCase):
    """An emergency unblock past the unallocated money comes off goals in
    proportion to what each one holds, and says so afterwards."""

    def setUp(self):
        self.user = make_user('unblocker@example.com')
        self.account = Account.objects.create(
            user=self.user, name='UPI', category=AccountCategory.DAILY_TRANSACTION,
            unblock_balance=Decimal('5000.00'), block_balance=Decimal('0.00'),
        )
        block_funds(user=self.user, account=self.account, amount=Decimal('1000.00'))

    def test_spread_is_proportional_to_what_each_goal_holds(self):
        big = Goal.objects.create(user=self.user, name='Big', target_amount=Decimal('5000.00'))
        small = Goal.objects.create(user=self.user, name='Small', target_amount=Decimal('5000.00'))
        services.add_funds_to_goal(user=self.user, goal=big, add_amount=Decimal('750.00'))
        services.add_funds_to_goal(user=self.user, goal=small, add_amount=Decimal('250.00'))

        from wallet.services import emergency_unblock_funds
        emergency_unblock_funds(user=self.user, account=self.account, amount=Decimal('400.00'))

        big.refresh_from_db()
        small.refresh_from_db()
        self.assertEqual(big.allocated_amount, Decimal('450.00'))
        self.assertEqual(small.allocated_amount, Decimal('150.00'))
        self.assertEqual(big.allocated_amount + small.allocated_amount, Decimal('600.00'))

    def test_goals_are_untouched_when_unallocated_money_covers_it(self):
        goal = Goal.objects.create(user=self.user, name='Laptop', target_amount=Decimal('5000.00'))
        services.add_funds_to_goal(user=self.user, goal=goal, add_amount=Decimal('400.00'))

        from wallet.services import emergency_unblock_funds
        emergency_unblock_funds(user=self.user, account=self.account, amount=Decimal('500.00'))

        goal.refresh_from_db()
        self.assertEqual(goal.allocated_amount, Decimal('400.00'))
