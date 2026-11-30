from pathlib import Path
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from monitoramento_diario.models import ImportacaoMonitoramento, ProfessorMonitorado, PreCadastroProfessor, ImportacaoAlertaCSV, LinhaMonitoramentoCSV
from monitoramento_diario.importacao import importar_planilha

User=get_user_model()
PLANILHA=Path(__file__).resolve().parent/'data'/'monitoramento_inicial.xlsx'

class ImportacaoMonitoramentoTests(TestCase):
    def test_importa_planilha_inicial_e_preserva_indicadores_da_fonte(self):
        batch=importar_planilha(str(PLANILHA),'monitoramento_inicial.xlsx')
        self.assertEqual(batch.total_registros,328)
        self.assertEqual(batch.total_professores,39)
        self.assertEqual(batch.registros.filter(atribuicao_vigente=True).count(),98)
        self.assertEqual(batch.registros.filter(teve_lancamento=True).count(),217)
        self.assertEqual(batch.registros.filter(teve_lancamento=False).count(),111)

    def test_importacao_nova_preserva_historico_e_marca_atual(self):
        first=importar_planilha(str(PLANILHA),'primeira.xlsx')
        second=importar_planilha(str(PLANILHA),'segunda.xlsx')
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertFalse(first.atual)
        self.assertTrue(second.atual)
        self.assertEqual(ImportacaoMonitoramento.objects.count(),2)
        self.assertEqual(first.registros.count(),328)
        self.assertEqual(second.registros.count(),328)

@override_settings(STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'}, 'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class AcessoMonitoramentoTests(TestCase):
    def setUp(self):
        importar_planilha(str(PLANILHA),'base.xlsx')
        self.coordenador=User.objects.create_superuser(cpf='11111111111',first_name='Coord',last_name='Teste',perfil='DIRECAO',password='SenhaCoord123')
        self.client=Client()

    def test_monitoramento_csv_paginacao_nao_quebra_na_primeira_pagina(self):
        batch=ImportacaoAlertaCSV.objects.create(arquivo_nome='teste.csv',importado_por=self.coordenador,total_linhas=51,status='CONCLUIDA')
        for i in range(51):
            LinhaMonitoramentoCSV.objects.create(importacao=batch,linha_origem=i+1,professor_nome=f'Professor {i}',status_vinculo='NAO_VINCULADO',status_notificacao='SEM_VINCULO')
        self.client.force_login(self.coordenador)
        for page_number in ('1','0','999','invalid'):
            response=self.client.get(reverse('monitoramento_diario:monitoramento_csv'),{'page':page_number})
            self.assertEqual(response.status_code,200, f'Página {page_number} deve renderizar sem EmptyPage')

    def test_processamento_csv_em_lotes_de_50_e_segundo_lote(self):
        import csv, io
        headers=['Professor atribuído','Escola','Etapa','Turno','Turma','Componente','Data do Último Lançamento','Dias Sem Lançamento','Possui estudante elegível Pé de Meia?']
        buffer=io.StringIO()
        writer=csv.DictWriter(buffer,fieldnames=headers)
        writer.writeheader()
        for i in range(51):
            writer.writerow({'Professor atribuído':f'Professor CSV {i+1}','Escola':'Escola Teste','Etapa':'Ensino Médio','Turno':'VESPERTINO','Turma':f'1A-{i+1}','Componente':'Matemática','Data do Último Lançamento':'30/11/2026','Dias Sem Lançamento':'0','Possui estudante elegível Pé de Meia?':'Não'})
        batch=ImportacaoAlertaCSV.objects.create(arquivo_nome='lotes.csv',importado_por=self.coordenador,total_linhas=51,status='PENDENTE',csv_bruto=buffer.getvalue())
        self.client.force_login(self.coordenador)
        url=reverse('monitoramento_diario:processar_lote_monitoramento_csv',args=[batch.pk])
        self.client.post(url)
        batch.refresh_from_db()
        self.assertEqual(batch.cursor_processamento,50)
        self.assertEqual(batch.status,'PROCESSANDO')
        self.assertEqual(batch.linhas.count(),50)
        self.client.post(url)
        batch.refresh_from_db()
        self.assertEqual(batch.cursor_processamento,51)
        self.assertEqual(batch.status,'CONCLUIDA')
        self.assertEqual(batch.linhas.count(),51)

    def test_pre_cadastro_publico_e_aprovacao_coordena(self):
        self.client.post(reverse('monitoramento_diario:pre_cadastro'),{
            'matricula':'107077','cpf':'52998224725','first_name':'Professor','last_name':'Teste',
            'email':'professor.teste@example.com','telefone':'65999999999','senha':'SenhaProf123','confirmar_senha':'SenhaProf123'
        })
        cadastro=PreCadastroProfessor.objects.get(cpf='52998224725')
        self.assertEqual(cadastro.status,'PENDENTE')
        self.assertFalse(User.objects.filter(cpf=cadastro.cpf).exists())
        self.client.force_login(self.coordenador)
        self.client.post(reverse('monitoramento_diario:analisar_pre_cadastro',args=[cadastro.pk]),{'acao':'aprovar','observacao':'Matrícula conferida'})
        usuario=User.objects.get(cpf=cadastro.cpf)
        self.assertTrue(usuario.is_active)
        self.assertEqual(usuario.perfil,'MONITORAMENTO')
        self.assertEqual(usuario.monitoramento_professor.matricula,'107077')
        cadastro.refresh_from_db()
        self.assertEqual(cadastro.status,'APROVADO')
        self.assertEqual(cadastro.senha_hash,'')


    def test_pre_cadastro_sem_matricula_e_correcao_posterior(self):
        self.client.post(reverse('monitoramento_diario:pre_cadastro'),{
            'matricula':'','cpf':'52998224725','first_name':'Professor','last_name':'Sem Matricula',
            'email':'sem.matricula@example.com','telefone':'65999999999','senha':'SenhaProf123','confirmar_senha':'SenhaProf123'
        })
        cadastro=PreCadastroProfessor.objects.get(cpf='52998224725')
        self.assertEqual(cadastro.status,'PENDENTE')
        self.assertEqual(cadastro.matricula,'')
        self.client.force_login(self.coordenador)
        self.client.post(reverse('monitoramento_diario:analisar_pre_cadastro',args=[cadastro.pk]),{'acao':'aprovar','observacao':'Cadastro sem matrícula'})
        cadastro.refresh_from_db()
        provisório=cadastro.professor
        self.assertIsNotNone(provisório)
        self.assertIsNone(provisório.matricula)
        self.client.post(reverse('monitoramento_diario:corrigir_matricula_professor',args=[provisório.pk]),{'matricula':'107077'})
        cadastro.refresh_from_db()
        professor=ProfessorMonitorado.objects.get(matricula='107077')
        self.assertEqual(cadastro.professor_id,professor.pk)
        self.assertTrue(professor.usuario_id)
        self.assertFalse(ProfessorMonitorado.objects.filter(pk=provisório.pk).exists())

    def test_perfil_monitoramento_nao_acessa_home_geral(self):
        professor=ProfessorMonitorado.objects.get(matricula='107077')
        usuario=User.objects.create_user(cpf='52998224725',first_name='Professor',last_name='Teste',perfil='MONITORAMENTO',password='SenhaProf123')
        professor.usuario=usuario; professor.save()
        self.client.force_login(usuario)
        response=self.client.get('/')
        self.assertRedirects(response,reverse('monitoramento_diario:meu_painel'))
        response=self.client.get(reverse('lista_alunos'))
        self.assertRedirects(response,reverse('monitoramento_diario:meu_painel'))
        response=self.client.get(reverse('monitoramento_diario:meu_painel'))
        self.assertEqual(response.status_code,200)

    def test_professor_nao_consulta_outro_professor(self):
        professor=ProfessorMonitorado.objects.get(matricula='107077')
        outro=ProfessorMonitorado.objects.exclude(matricula='107077').first()
        usuario=User.objects.create_user(cpf='52998224725',first_name='Professor',last_name='Teste',perfil='MONITORAMENTO',password='SenhaProf123')
        professor.usuario=usuario; professor.save()
        self.client.force_login(usuario)
        response=self.client.get(reverse('monitoramento_diario:professor_detalhe',args=[outro.pk]))
        self.assertEqual(response.status_code,403)

@override_settings(STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'}, 'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class MonitoramentoR37Tests(TestCase):
    def setUp(self):
        importar_planilha(str(PLANILHA),'base_r37.xlsx')
        self.coord=User.objects.create_superuser(cpf='11111111111',first_name='Coord',last_name='R37',perfil='DIRECAO',password='SenhaCoord123')
        self.client=Client()

    def test_score_consistencia_tem_limites_e_indicador_explicativo(self):
        from monitoramento_diario.views import score_consistencia
        professor=ProfessorMonitorado.objects.first()
        registros=professor.atribuicoes.filter(importacao__atual=True)
        score=score_consistencia(registros)
        self.assertGreaterEqual(score['score'],0)
        self.assertLessEqual(score['score'],100)
        self.assertIn('não percentual oficial',score['explicacao'].lower())

    def test_coordenacao_acessa_conferencia_ano_e_cria_itens(self):
        self.client.force_login(self.coord)
        response=self.client.get(reverse('monitoramento_diario:conferencia_ano'))
        self.assertEqual(response.status_code,200)
        from monitoramento_diario.models import ConferenciaAnoLetivo
        self.assertGreater(ConferenciaAnoLetivo.objects.count(),0)

    def test_chat_status_e_envio_de_mensagem(self):
        outro=User.objects.create_user(cpf='22222222222',first_name='Outro',perfil='DIRECAO',password='SenhaOutro123')
        self.client.force_login(self.coord)
        response=self.client.post(reverse('monitoramento_diario:chat_status'),{'status':'DISPONIVEL'})
        self.assertEqual(response.status_code,200)
        response=self.client.post(reverse('monitoramento_diario:chat_enviar',args=[outro.pk]),{'texto':'Olá, teste de chat'})
        self.assertEqual(response.status_code,200)
        from monitoramento_diario.models import ChatMensagem
        self.assertEqual(ChatMensagem.objects.count(),1)

class EmailAtivacaoMonitoramentoTests(TestCase):
    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', EMAIL_HOST_USER='geredu@example.com', EMAIL_HOST_PASSWORD='fake-app-password', DEFAULT_FROM_EMAIL='geredu@example.com')
    def test_email_evento_registra_sucesso(self):
        from monitoramento_diario.views import email_professor_evento
        from monitoramento_diario.models import EmailNotificacaoMonitoramento
        self.assertTrue(email_professor_evento('professor@example.com','Teste aprovação','Mensagem teste',evento='TESTE'))
        log=EmailNotificacaoMonitoramento.objects.get(evento='TESTE')
        self.assertTrue(log.enviado)
        self.assertEqual(log.destinatario,'professor@example.com')
        self.assertEqual(log.erro,'')

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend', EMAIL_HOST_USER='', EMAIL_HOST_PASSWORD='', DEFAULT_FROM_EMAIL='')
    def test_smtp_nao_configurado_registra_falha(self):
        from monitoramento_diario.views import email_professor_evento
        from monitoramento_diario.models import EmailNotificacaoMonitoramento
        self.assertFalse(email_professor_evento('professor@example.com','Teste aprovação','Mensagem teste',evento='TESTE'))
        log=EmailNotificacaoMonitoramento.objects.get(evento='TESTE')
        self.assertFalse(log.enviado)
        self.assertIn('SMTP não configurado',log.erro)


class ConfigEmailMonitoramentoTests(TestCase):
    def test_senha_smtp_criptografa_e_revela_apenas_via_metodo(self):
        from monitoramento_diario.models import ConfigEmailMonitoramento
        cfg=ConfigEmailMonitoramento(usuario_smtp='teste@example.com')
        cfg.definir_senha('senha-de-aplicativo-teste')
        self.assertNotIn('senha-de-aplicativo-teste',cfg.senha_smtp_criptografada)
        self.assertEqual(cfg.obter_senha(),'senha-de-aplicativo-teste')


class ResendAPIR54Tests(TestCase):
    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend', DEFAULT_FROM_EMAIL='sender@example.test')
    def test_resend_api_envia_por_https_e_registra(self):
        from unittest.mock import patch, MagicMock
        from monitoramento_diario.models import ConfigEmailMonitoramento, EmailNotificacaoMonitoramento
        from monitoramento_diario.views import email_professor_evento
        cfg=ConfigEmailMonitoramento.objects.create(provedor='RESEND_API',email_remetente='sender@example.test')
        cfg.definir_chave_api('re_test_key'); cfg.save()
        response=MagicMock(); response.status=200; response.read.return_value=b'{"id":"test-id"}'; response.__enter__.return_value=response; response.__exit__.return_value=None
        with patch('urllib.request.urlopen',return_value=response) as mocked:
            self.assertTrue(email_professor_evento('recipient@example.test','Assunto','Mensagem',evento='TESTE_R54'))
        mocked.assert_called_once()
        request=mocked.call_args.args[0]
        self.assertEqual(request.get_header('User-agent'),'GerEdu-Mailer/55.0 (Django; HTTPS API)')
        self.assertEqual(request.get_header('Accept'),'application/json')
        log=EmailNotificacaoMonitoramento.objects.filter(evento='TESTE_R54').latest('tentado_em')
        self.assertTrue(log.enviado)
        self.assertEqual(log.erro,'')

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend', DEFAULT_FROM_EMAIL='sender@example.test')
    def test_resend_403_1010_registra_diagnostico(self):
        from unittest.mock import patch
        from monitoramento_diario.models import ConfigEmailMonitoramento, EmailNotificacaoMonitoramento
        from monitoramento_diario.views import email_professor_evento
        import urllib.error, io
        cfg=ConfigEmailMonitoramento.objects.create(provedor='RESEND_API',email_remetente='sender@example.test')
        cfg.definir_chave_api('re_test_key'); cfg.save()
        exc=urllib.error.HTTPError('https://api.resend.com/emails',403,'Forbidden',{},io.BytesIO(b'{\"code\":\"1010\"}'))
        with patch('urllib.request.urlopen',side_effect=exc):
            self.assertFalse(email_professor_evento('recipient@example.test','Assunto','Mensagem',evento='TESTE_1010'))
        log=EmailNotificacaoMonitoramento.objects.filter(evento='TESTE_1010').latest('tentado_em')
        self.assertFalse(log.enviado)
        self.assertIn('HTTP 403',log.erro)
        self.assertIn('User-Agent GerEdu explícito foi enviado',log.erro)
