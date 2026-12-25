"""
Shared and group accounts: who can see what, who can take money back out,
and the fact that nobody joins anything without accepting first.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from wallet.models import Account, AccountCategory
from wallet.services import contribute_to_shared_account

from . import services
from .models import GroupInvite, SharedAccountMember, SharedAccountRole

User = get_user_model()


def make_user(email):
    user = User.objects.create_user(username=email.split('@')[0], email=email, password='StrongPass123!')
    user.set_mpin('1234')
    user.save(update_fields=['mpin_hash'])
    return user


def give_account(user, amount='5000.00'):
    return Account.objects.create(
        user=user, name='UPI', category=AccountCategory.DAILY_TRANSACTION,
        unblock_balance=Decimal(amount), block_balance=Decimal('0.00'),
    )


class SharedAccountTests(TestCase):
    def setUp(self):
        self.alice = make_user('alice@example.com')
        self.bob = make_user('bob@example.com')
        self.alice_account = give_account(self.alice)
        self.bob_account = give_account(self.bob)
        self.login(self.alice)

    def login(self, user):
        self.client.force_login(user)
        session = self.client.session
        session['gullak_unlocked'] = True
        session.save()

    def _group_with_both(self):
        account = services.create_shared_group_account(
            creator=self.alice, name='Goa Trip', occasion_name='Trip fund',
        )
        invite = services.send_invite(inviter=self.alice, invited_username='bob', account=account)
        services.respond_to_invite(user=self.bob, invite=invite, accept=True)
        return account

    def test_creating_a_pair_account_makes_the_creator_an_equal_member(self):
        self.client.post(reverse('social:shared_account_create'), {'kind': 'pair', 'name': 'Us two'})
        account = Account.objects.get(name='Us two')
        membership = SharedAccountMember.objects.get(account=account, user=self.alice)
        self.assertEqual(membership.role, SharedAccountRole.MEMBER)

    def test_creating_a_group_makes_the_creator_admin(self):
        self.client.post(reverse('social:shared_account_create'), {
            'kind': 'group', 'name': 'Flat 302', 'occasion_name': 'Rent pot',
        })
        account = Account.objects.get(name='Flat 302')
        membership = SharedAccountMember.objects.get(account=account, user=self.alice)
        self.assertEqual(membership.role, SharedAccountRole.ADMIN)

    def test_an_invite_does_not_add_anyone_until_it_is_accepted(self):
        account = services.create_shared_group_account(
            creator=self.alice, name='Goa Trip', occasion_name='Trip fund',
        )
        self.client.post(reverse('social:send_invite', args=[account.pk]), {'invited_username': 'bob'})
        self.assertFalse(SharedAccountMember.objects.filter(account=account, user=self.bob).exists())

        invite = GroupInvite.objects.get(account=account, invited_user=self.bob)
        self.login(self.bob)
        self.client.post(reverse('social:respond_invite', args=[invite.pk]), {'accept': 'true'})
        self.assertTrue(SharedAccountMember.objects.filter(account=account, user=self.bob).exists())

    def test_declining_an_invite_leaves_the_group_alone(self):
        account = services.create_shared_group_account(
            creator=self.alice, name='Goa Trip', occasion_name='Trip fund',
        )
        invite = services.send_invite(inviter=self.alice, invited_username='bob', account=account)
        self.login(self.bob)
        self.client.post(reverse('social:respond_invite', args=[invite.pk]), {'accept': 'false'})
        self.assertFalse(SharedAccountMember.objects.filter(account=account, user=self.bob).exists())

    def test_contributing_moves_money_into_the_pool(self):
        account = self._group_with_both()
        self.client.post(reverse('social:shared_contribute', args=[account.pk]), {
            'from_account': self.alice_account.id, 'amount': '1000.00', 'client_request_id': 'c-1',
        })
        account.refresh_from_db()
        self.alice_account.refresh_from_db()
        self.assertEqual(account.block_balance, Decimal('1000.00'))
        self.assertEqual(self.alice_account.unblock_balance, Decimal('4000.00'))

    def test_the_page_shows_your_own_figure_and_one_combined_other(self):
        account = self._group_with_both()
        contribute_to_shared_account(
            user=self.alice, from_account=self.alice_account, shared_account=account, amount=Decimal('1000.00'),
        )
        contribute_to_shared_account(
            user=self.bob, from_account=self.bob_account, shared_account=account, amount=Decimal('600.00'),
        )
        response = self.client.get(reverse('social:shared_account_detail', args=[account.pk]))
        self.assertEqual(response.context['own_contribution'], Decimal('1000.00'))
        self.assertEqual(response.context['others_aggregate'], Decimal('600.00'))
        # Nothing in the page context breaks the aggregate-only rule.
        self.assertNotIn('contributions', response.context)

    def test_you_can_only_take_back_what_you_put_in(self):
        account = self._group_with_both()
        contribute_to_shared_account(
            user=self.alice, from_account=self.alice_account, shared_account=account, amount=Decimal('1000.00'),
        )
        contribute_to_shared_account(
            user=self.bob, from_account=self.bob_account, shared_account=account, amount=Decimal('2000.00'),
        )
        self.client.post(reverse('social:shared_emergency_unblock', args=[account.pk]), {
            'to_account': self.alice_account.id, 'amount': '1500.00', 'client_request_id': 'u-1',
        })
        account.refresh_from_db()
        self.assertEqual(account.block_balance, Decimal('3000.00'))

        self.client.post(reverse('social:shared_emergency_unblock', args=[account.pk]), {
            'to_account': self.alice_account.id, 'amount': '1000.00', 'client_request_id': 'u-2',
        })
        account.refresh_from_db()
        self.assertEqual(account.block_balance, Decimal('2000.00'))

    def test_a_non_member_gets_a_404_not_a_403(self):
        account = services.create_shared_group_account(
            creator=self.alice, name='Private pot', occasion_name='Secret',
        )
        self.login(self.bob)
        self.assertEqual(
            self.client.get(reverse('social:shared_account_detail', args=[account.pk])).status_code, 404
        )

    def test_a_pair_account_stops_at_two_people(self):
        carol = make_user('carol@example.com')
        account = services.create_shared_pair_account(creator=self.alice, name='Us two')
        invite = services.send_invite(inviter=self.alice, invited_username='bob', account=account)
        services.respond_to_invite(user=self.bob, invite=invite, accept=True)
        self.client.post(reverse('social:send_invite', args=[account.pk]), {'invited_username': 'carol'})
        self.assertFalse(GroupInvite.objects.filter(account=account, invited_user=carol).exists())

    def test_the_admin_cannot_leave_while_others_remain(self):
        account = self._group_with_both()
        self.client.post(reverse('social:leave_account', args=[account.pk]))
        self.assertTrue(SharedAccountMember.objects.filter(account=account, user=self.alice).exists())

    def test_admin_handover_needs_the_other_person_to_accept(self):
        account = self._group_with_both()
        self.client.post(reverse('social:request_admin_transfer', args=[account.pk]), {
            'target_username': 'bob',
        })
        bob_membership = SharedAccountMember.objects.get(account=account, user=self.bob)
        self.assertEqual(bob_membership.role, SharedAccountRole.MEMBER)

        from .models import AdminTransferRequest
        request_obj = AdminTransferRequest.objects.get(account=account, target_user=self.bob)
        self.login(self.bob)
        self.client.post(reverse('social:respond_admin_transfer', args=[request_obj.pk]), {'accept': 'true'})
        bob_membership.refresh_from_db()
        self.assertEqual(bob_membership.role, SharedAccountRole.ADMIN)

    def test_opening_notifications_marks_them_read(self):
        account = services.create_shared_group_account(
            creator=self.alice, name='Goa Trip', occasion_name='Trip fund',
        )
        services.send_invite(inviter=self.alice, invited_username='bob', account=account)
        self.login(self.bob)
        self.assertEqual(services.unread_count(self.bob), 1)
        self.client.get(reverse('social:notifications'))
        self.assertEqual(services.unread_count(self.bob), 0)
