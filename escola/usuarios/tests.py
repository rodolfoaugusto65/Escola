from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

User = get_user_model()


class UsuarioEmailOpcionalTests(TestCase):
    def test_usuario_pode_ser_criado_sem_sobrenome_e_sem_email(self):
        usuario = User.objects.create_user(
            cpf='11111111111',
            first_name='Teste',
            perfil='PROF',
            password='SenhaTeste123',
        )
        self.assertEqual(usuario.last_name, '')
        self.assertIsNone(usuario.email)

    def test_email_vazio_e_normalizado_para_null(self):
        usuario = User.objects.create_user(
            cpf='22222222222',
            first_name='Teste',
            last_name='Email',
            perfil='PROF',
            password='SenhaTeste123',
            email='   ',
        )
        self.assertIsNone(usuario.email)

    def test_email_preenchido_mantem_unicidade(self):
        User.objects.create_user(
            cpf='33333333333',
            first_name='Primeiro',
            last_name='Usuário',
            perfil='PROF',
            password='SenhaTeste123',
            email='unico@example.com',
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    cpf='44444444444',
                    first_name='Segundo',
                    last_name='Usuário',
                    perfil='PROF',
                    password='SenhaTeste123',
                    email='unico@example.com',
                )
