from django.apps import AppConfig


class AiTrainingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'ai_training'
    verbose_name = 'AI动作纠正系统'

    def ready(self):
        import ai_training.signals
