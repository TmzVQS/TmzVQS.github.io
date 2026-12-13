# TmzVQS.github.io

La vitrine de mes projets : **https://tmzvqs.github.io/**

Une seule page HTML autonome (CSS, données et filtre intégrés) : aucune police, image ou requête externe,
elle s'affiche instantanément.

- `gabarit.html` : la mise en page · `generer.py` : lit mes dépôts publics sur GitHub et écrit `index.html`.
- GitHub Actions régénère et publie la page à chaque push et chaque nuit : un nouveau dépôt public ou une
  nouvelle version apparaît tout seul.
- Local : `python3 generer.py` (utilise `gh auth token`). Cacher un dépôt : `EXCLURE` ; mettre en avant : `A_LA_UNE`.
