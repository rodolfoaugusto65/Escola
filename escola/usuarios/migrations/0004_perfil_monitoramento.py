from django.db import migrations, models


def criar_perfil_monitoramento(apps, schema_editor):
    PerfilAcesso = apps.get_model('usuarios', 'PerfilAcesso')
    PerfilAcesso.objects.get_or_create(
        codigo='MONITORAMENTO',
        defaults={
            'nome': 'Professor(a) — Monitoramento',
            'descricao': 'Acesso limitado exclusivamente ao Monitoramento do Diário Eletrônico. Conta liberada mediante aprovação da coordenação.',
            'permissoes': [],
            'ativo': True,
        },
    )

def remover_perfil_monitoramento(apps, schema_editor):
    # Perfil e permissões são dados de acesso; o rollback não os apaga automaticamente.
    pass

class Migration(migrations.Migration):
    dependencies = [('usuarios', '0003_perfis_acesso_e_promocao_gerencial')]
    operations = [
        migrations.AlterField(
            model_name='usuario', name='perfil',
            field=models.CharField(choices=[('DIRECAO','Direção'),('COORD','Coordenador(a)'),('SECRETARIA','Secretária(o)'),('TEC_ADM','Técnico Administrativo'),('PROF','Professor(a)'),('MONITORAMENTO','Professor(a) — Monitoramento')], default='PROF', max_length=20, verbose_name='Perfil do Usuário'),
        ),
        migrations.RunPython(criar_perfil_monitoramento, remover_perfil_monitoramento),
    ]
