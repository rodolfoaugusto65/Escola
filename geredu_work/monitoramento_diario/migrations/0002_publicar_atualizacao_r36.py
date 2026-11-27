from django.db import migrations

VERSAO='2026.11.26-r36'
TITULO='Monitoramento do Diário Eletrônico e compatibilidade do duende'
TEXTO='''Esta atualização adiciona ao GerEdu o módulo Monitoramento do Diário Eletrônico, com importação da planilha inicial, histórico de importações, filtros para coordenação, detalhamento de professores, identificação de inconsistências verificáveis e acompanhamento de providências.\n\nInclui pré-cadastro público de professores, conferência da matrícula na planilha e aprovação/ativação exclusiva pela coordenação. A conta aprovada recebe perfil restrito de Monitoramento, que não acessa os módulos gerais do GerEdu nem dados de outros professores.\n\nA carga inicial usa o relatório recebido (328 atribuições e 39 professores). A fonte não contém percentual individual explícito, portanto o sistema não inventa o cálculo de 75%.\n\nDiagnóstico do duende: a regra antiga de movimento reduzido desativava todas as animações enquanto moedas/brilhos permaneciam com opacidade zero, fazendo-os desaparecer em alguns navegadores/configurações. Corrigido com efeito explícito e versão estática acessível. O duende recebeu melhorias de compatibilidade: animação independente das moedas/brilhos, tratamento de preferência de movimento reduzido, fallback visual leve quando WebGL/Three.js não estiver disponível e ajuste de redimensionamento para navegadores sem ResizeObserver.\n\nPreservação: o módulo é aditivo; importações anteriores e histórico de acompanhamento permanecem armazenados. Nenhum módulo existente é removido.'''

def publicar(apps, schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema')
    Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo=TITULO;obj.texto=TEXTO;obj.ativo=True;obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0001_initial'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
