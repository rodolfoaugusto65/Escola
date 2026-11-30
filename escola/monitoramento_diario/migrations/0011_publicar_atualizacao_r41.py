from django.db import migrations
VERSAO='2026.11.26-r41'
TITULO='Cadastro de professores e monitoramento redesenhados'
TEXTO='GerEdu R41: remoção da entrada Chat na barra lateral, mantendo acesso pelo atalho superior; cadastro de professor redesenhado com foto opcional, pré-visualização e formulário responsivo; painéis individuais da coordenação e do professor com hierarquia visual refinada e adaptação para celular. Alterações aditivas, preservando regras de acesso e dados existentes. Faça backup, atualize os arquivos e execute as migrações. Verifique a configuração de armazenamento de mídia para fotos.'
def publicar(apps,schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema'); Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete(); obj.titulo=TITULO; obj.texto=TEXTO; obj.ativo=True; obj.save()
def retirar(apps,schema_editor): apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()
class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0010_r41_foto_professor'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
