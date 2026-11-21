# Procédure de déploiement

Les déploiements en production ont lieu le mardi et le jeudi, entre 10 h et 12 h.
Chaque mise en production passe par une revue de code et des tests automatisés dans la CI.

En cas d'échec, le retour arrière se fait avec la commande `make rollback` dans un délai de 15 minutes.
