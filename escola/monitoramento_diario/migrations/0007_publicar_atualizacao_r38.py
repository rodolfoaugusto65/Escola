from django.db import migrations

VERSAO='2026.11.26-r38'
TITULO='Chat integrado, monitoramento responsivo e matrícula funcional pendente'
TEXTO='''O GerEdu R38 amplia o monitoramento e a experiência de uso.

Chat: janela flutuante integrada ao sistema, com lista de contatos, presença Disponível/Ausente/Offline, indicador de mensagens não lidas e conversa que pode ser minimizada, maximizada, restaurada ou fechada. O layout foi adaptado para celular.

Coordenação: painel individual dos professores em cartões, com score de consistência, atribuições, status de acesso e alerta persistente de matrícula funcional pendente.

Professor: painel mais claro, com atribuições, lançamento indicado e percentual sobre as atribuições importadas, vigentes sem lançamento, score, origem/data da importação e alertas por turma e componente. Os dados apresentados não substituem o Diário Eletrônico nem representam percentual oficial de 75%.

Fechamento anual: conferência por professor, turma e componente em cartões, com os quatro bimestres, observação, status e indicador de progresso do filtro.

Cadastro: a matrícula funcional pode ficar em branco no pré-cadastro. A coordenação poderá aprovar cadastro provisório; o sistema manterá alerta e permitirá corrigir/mesclar o vínculo posteriormente.

Duende: fallback animado leve é exibido desde o carregamento e funciona mesmo quando WebGL, Three.js ou o CDN falham. Quando o 3D é carregado, ele passa a ser exibido.

Preservação: alterações aditivas e históricos preservados. Execute as migrações após atualizar o código.'''

def publicar(apps, schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema')
    Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo=TITULO; obj.texto=TEXTO; obj.ativo=True; obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0006_r38_precadastro_matricula_opcional'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
