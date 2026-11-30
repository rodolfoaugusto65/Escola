from django.db import migrations

VERSAO='2026.11.26-r40'
TITULO='Chat redesenhado, monitoramento responsivo e Duende estável'
TEXTO='GerEdu R40: correções visuais e de usabilidade após validação por capturas de tela.\n\nChat: acesso principal pelo ícone de conversas junto ao menu do usuário na barra superior; contador de mensagens não lidas; painel reposicionado; janela de conversa arrastável no desktop, minimizável, maximizável e restaurável; barra de emoticons para inserir emojis no texto; layout adaptado para celular.\n\nMonitoramento: cartões individuais dos professores reorganizados em grade responsiva, com largura mínima maior, melhor espaçamento, cabeçalhos e botões alinhados para evitar cartões excessivamente estreitos e sobreposição.\n\nDuende: o canvas 3D foi desativado na exibição principal devido a inconsistências visuais observadas no Chrome. O sistema usa uma animação CSS leve e compatível, com movimento suave e suporte a redução de movimento, evitando dependência de WebGL para a animação visível.\n\nEsta atualização é visual e de usabilidade; não altera regras de negócio nem dados existentes. Faça backup, atualize os arquivos e execute as migrações.'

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
    dependencies=[('monitoramento_diario','0008_publicar_atualizacao_r39'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
