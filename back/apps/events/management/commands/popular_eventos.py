from django.core.management.base import BaseCommand, CommandError

class Command(BaseCommand):
    help = 'Desabilitado: a versão anterior apagava eventos e um organizador de teste.'

    def handle(self, *args, **kwargs):
        raise CommandError(
            'popular_eventos está desabilitado porque apagava eventos, inscrições e avaliações. '
            'Use apenas um procedimento de demonstração isolado e autorizado.'
        )
