from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0013_publicar_atualizacao_r43')]
    operations=[
        migrations.AddIndex(
            model_name='chatmensagem',
            index=models.Index(fields=['destinatario','remetente','enviada_em'],name='chat_msg_rec_date_idx'),
        ),
    ]
