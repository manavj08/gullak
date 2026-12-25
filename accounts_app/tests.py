"""
Registration, the MPIN, and password reset — now that reset is a page on
this site rather than a link into a separate frontend.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from wallet.models import Account, AccountCategory

User = get_user_model()


class RegistrationTests(TestCase):
    def test_signing_up_creates_the_account_and_its_gullak(self):
        response = self.client.post(reverse('accounts:register'), {
            'username': 'riya', 'email': 'riya@example.com', 'first_name': 'Riya',
            'phone': '', 'password': 'StrongPass123!', 'confirm_password': 'StrongPass123!',
        })
        self.assertRedirects(response, reverse('accounts:mpin_setup'))
        user = User.objects.get(email='riya@example.com')
        self.assertEqual(
            Account.objects.filter(user=user, category=AccountCategory.GULLAK).count(), 1
        )

    def test_mismatched_passwords_stop_the_signup(self):
        self.client.post(reverse('accounts:register'), {
            'username': 'riya', 'email': 'riya@example.com', 'first_name': 'Riya',
            'phone': '', 'password': 'StrongPass123!', 'confirm_password': 'Different123!',
        })
        self.assertFalse(User.objects.filter(email='riya@example.com').exists())

    def test_a_weak_password_is_refused(self):
        self.client.post(reverse('accounts:register'), {
            'username': 'riya', 'email': 'riya@example.com', 'first_name': 'Riya',
            'phone': '', 'password': '12345678', 'confirm_password': '12345678',
        })
        self.assertFalse(User.objects.filter(email='riya@example.com').exists())

    def test_the_same_email_cannot_be_used_twice(self):
        User.objects.create_user(username='first', email='taken@example.com', password='StrongPass123!')
        self.client.post(reverse('accounts:register'), {
            'username': 'second', 'email': 'taken@example.com', 'first_name': 'Two',
            'phone': '', 'password': 'StrongPass123!', 'confirm_password': 'StrongPass123!',
        })
        self.assertEqual(User.objects.filter(email='taken@example.com').count(), 1)

    def test_setting_an_mpin_opens_the_app(self):
        self.client.post(reverse('accounts:register'), {
            'username': 'riya', 'email': 'riya@example.com', 'first_name': 'Riya',
            'phone': '', 'password': 'StrongPass123!', 'confirm_password': 'StrongPass123!',
        })
        response = self.client.post(reverse('accounts:mpin_setup'), {'mpin': '1234', 'confirm_mpin': '1234'})
        self.assertRedirects(response, reverse('wallet:home'))
        self.assertTrue(User.objects.get(email='riya@example.com').has_mpin())

    def test_an_mpin_of_the_wrong_length_is_refused(self):
        self.client.post(reverse('accounts:register'), {
            'username': 'riya', 'email': 'riya@example.com', 'first_name': 'Riya',
            'phone': '', 'password': 'StrongPass123!', 'confirm_password': 'StrongPass123!',
        })
        self.client.post(reverse('accounts:mpin_setup'), {'mpin': '12', 'confirm_mpin': '12'})
        self.assertFalse(User.objects.get(email='riya@example.com').has_mpin())


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='riya', email='riya@example.com', password='StrongPass123!',
        )

    def test_a_reset_email_goes_out_with_a_link_to_this_site(self):
        self.client.post(reverse('accounts:password_reset'), {'email': 'riya@example.com'})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/password/reset/', mail.outbox[0].body)

    def test_an_unknown_email_gets_the_same_answer_and_no_mail(self):
        response = self.client.post(reverse('accounts:password_reset'), {'email': 'nobody@example.com'})
        self.assertContains(response, 'Check your email')
        self.assertEqual(len(mail.outbox), 0)

    def test_a_valid_link_lets_the_password_be_changed(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        response = self.client.post(reverse('accounts:password_reset_confirm', args=[uid, token]), {
            'new_password': 'BrandNewPass123!', 'confirm_password': 'BrandNewPass123!',
        })
        self.assertRedirects(response, reverse('accounts:login'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('BrandNewPass123!'))

    def test_a_link_cannot_be_used_twice(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        self.client.post(reverse('accounts:password_reset_confirm', args=[uid, token]), {
            'new_password': 'BrandNewPass123!', 'confirm_password': 'BrandNewPass123!',
        })
        response = self.client.get(reverse('accounts:password_reset_confirm', args=[uid, token]))
        self.assertEqual(response.status_code, 400)

    def test_a_tampered_token_is_rejected(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        response = self.client.get(reverse('accounts:password_reset_confirm', args=[uid, 'made-up-token']))
        self.assertEqual(response.status_code, 400)


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='riya', email='riya@example.com', password='StrongPass123!',
        )
        self.user.set_mpin('1234')
        self.user.save(update_fields=['mpin_hash'])
        self.client.force_login(self.user)
        session = self.client.session
        session['gullak_unlocked'] = True
        session.save()

    def test_details_can_be_edited(self):
        self.client.post(reverse('accounts:profile'), {
            'action': 'profile', 'first_name': 'Riya', 'last_name': 'Sharma',
            'username': 'riya', 'phone': '', 'upi_id': 'riya@okaxis', 'daily_reminder_time': '',
        })
        self.user.refresh_from_db()
        self.assertEqual(self.user.last_name, 'Sharma')
        self.assertEqual(self.user.upi_id, 'riya@okaxis')

    def test_a_bad_upi_id_is_refused(self):
        self.client.post(reverse('accounts:profile'), {
            'action': 'profile', 'first_name': '', 'last_name': '', 'username': 'riya',
            'phone': '', 'upi_id': 'nonsense', 'daily_reminder_time': '',
        })
        self.user.refresh_from_db()
        self.assertIsNone(self.user.upi_id)

    def test_changing_the_password_needs_the_current_one(self):
        self.client.post(reverse('accounts:profile'), {
            'action': 'password', 'old_password': 'WrongPass123!',
            'new_password': 'BrandNewPass123!', 'confirm_password': 'BrandNewPass123!',
        })
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('StrongPass123!'))

    def test_changing_the_password_keeps_you_signed_in(self):
        self.client.post(reverse('accounts:profile'), {
            'action': 'password', 'old_password': 'StrongPass123!',
            'new_password': 'BrandNewPass123!', 'confirm_password': 'BrandNewPass123!',
        })
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)

    def test_locking_now_closes_the_app_until_the_mpin_is_entered(self):
        self.client.post(reverse('accounts:lock_now'))
        self.assertRedirects(self.client.get(reverse('wallet:home')), '/unlock/?next=/home/')

    def test_username_lookup_only_says_whether_someone_exists(self):
        User.objects.create_user(username='bob', email='bob@example.com', password='StrongPass123!')
        found = self.client.get(reverse('accounts:username_lookup'), {'username': 'bob'}).json()
        self.assertTrue(found['found'])
        self.assertEqual(set(found) - {'found', 'username', 'id'}, set())
        missing = self.client.get(reverse('accounts:username_lookup'), {'username': 'ghost'}).json()
        self.assertFalse(missing['found'])
