from django.db import migrations

VERSAO='2026.11.26-r37'
TITULO='Monitoramento ampliado, chat, fechamento anual e duende compatível'
TEXTO='''Esta atualização amplia o Monitoramento do Diário Eletrônico no GerEdu. A coordenação pode registrar notas e orientações individuais, vinculá-las a registros e optar pelo envio de e-mail. Ao aprovar um pré-cadastro, o sistema tenta enviar confirmação de ativação por e-mail; falha de SMTP não desfaz a ativação.

O portal do professor ficou mais didático, com índice de consistência explicável, alertas por turma/componente, ações sugeridas e notas da coordenação. O índice de 0 a 100 é operacional e não equivale ao percentual oficial de aulas lançadas.

Foi adicionado módulo de conferência/fechamento do ano letivo, com checklist dos quatro bimestres por professor, turma e componente. A coordenação confirma os status manualmente; o sistema não presume que um bimestre está regular.

Chat interno com mensagens diretas e status Disponível, Ausente e Offline, com presença baseada em atividade recente.

Duende: moedas/brilhos usam Web Animations API para reduzir conflitos entre CSS e navegadores; a camada foi ajustada e há comportamento estático acessível para preferência de movimento reduzido. O 3D ainda depende de WebGL e carregamento do Three.js; o fallback continua disponível.

Preservação: alterações aditivas, mantendo módulos, dados, importações e históricos existentes.'''
def publicar(apps,schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema'); Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete();obj.titulo=TITULO;obj.texto=TEXTO;obj.ativo=True;obj.save()
def retirar(apps,schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()
class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0003_r37_monitoramento_chat_fechamento'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
