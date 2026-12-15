# TmzVQS.github.io

La vitrine de mes projets : **https://tmzvqs.github.io/**

Une seule page HTML autonome (CSS, données et filtre intégrés, aucun script externe ; les trois polices sont
dans `polices/`) : elle s'affiche instantanément. Les captures (`images/`, ~15 Ko chacune) se chargent à mesure qu'on fait défiler. Un clic sur une appli ouvre un panneau avec son README (`lecture/<dépôt>.html`, généré) et ses téléchargements.
Les boutons « Télécharger » pointent directement sur les fichiers (APK, .zip Mac, .exe, AppImage) de la
dernière version de chaque dépôt.

- `gabarit.html` : la mise en page · `generer.py` : lit mes dépôts publics sur GitHub et écrit `index.html`.
- GitHub Actions régénère et publie la page à chaque push et chaque nuit : un nouveau dépôt public ou une
  nouvelle version apparaît tout seul.
- Local : `python3 generer.py` (utilise `gh auth token`). Cacher un dépôt : `EXCLURE` ; ordre : `EN_PREMIER` ;
  texte simple : `SIMPLE` ; changer une capture : remplacer `images/<dépôt>.webp`.
