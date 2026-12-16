# Intégration du diagnostic PANDA V3 (modèle de recette uniquement)

Ne rien publier jusqu'au choix de l'origine HTTPS autorisée et à la validation de la page parente. Le snippet ci-dessous n'est pas à coller en l'état : remplacer l'URL de démonstration par l'URL de préproduction HTTPS, configurer PANDA_PARENT_ORIGIN sur l'origine exacte de la page Système.io. Si le referrer ne donne pas l'origine, une hauteur initiale et le scroll doivent rester utilisables.

```html
<iframe id="panda-diagnostic" title="Auto-diagnostic PANDA"
 src="https://diagnostic.exemple.test/"
 style="width:100%;height:900px;border:0;display:block"
 referrerpolicy="strict-origin-when-cross-origin"></iframe>
<script>
(() => {
 const iframe = document.getElementById('panda-diagnostic');
 const origin = new URL(iframe.src).origin;
 window.addEventListener('message', e => {
   if (e.origin !== origin || e.source !== iframe.contentWindow) return;
   if (!e.data || Object.keys(e.data).length !== 1) return;
   const h = e.data.height;
   if (typeof h !== 'number' || !Number.isFinite(h) || h < 300 || h > 20000) return;
   iframe.style.height = Math.ceil(h) + 'px';
 });
})();
</script>
```

La page parente ne reçoit ni scores, ni prénom, ni email (seulement une hauteur, qui peut indirectement varier avec le contenu). Vérifier que le parent ne réinjecte pas de tracking ou ne bloque pas les scripts, que le diagnostic, le processus d'email, le téléchargement et le partage fonctionnent et qu'une navigation d'offre ne transmet pas les résultats. Ne jamais utiliser un event listener sans vérification d'origine et de source.
