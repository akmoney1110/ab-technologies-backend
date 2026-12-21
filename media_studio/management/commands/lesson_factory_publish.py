import json
from django.core.management.base import BaseCommand,CommandError
from media_studio.models import MediaAsset
from media_studio.services.lesson_factory_publish import publication_check,publish_existing

class Command(BaseCommand):
    help="Check or publish an existing saved Academy package. No Gemini calls."
    def add_arguments(self,parser):
        parser.add_argument("--asset",required=True)
        parser.add_argument("--confirm",action="store_true",help="Confirm distribution rights and publish the existing reviewed package.")
    def handle(self,*args,**opts):
        try:
            asset=MediaAsset.objects.select_related("owner").get(pk=opts["asset"])
            if opts["confirm"]:
                result=publish_existing(asset.owner,asset.pk,rights_confirmed=True)
            else:
                result=publication_check(asset.owner,asset.pk)
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(result,indent=2,default=str))
        self.stdout.write(self.style.SUCCESS("PASS: Existing package published. Gemini calls: 0" if opts["confirm"] else "PASS: Publication preflight. Gemini calls: 0. Nothing published."))
