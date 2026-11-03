# Glossaire immobilier

Le vocabulaire commun aux features Estimations, Mandats et Acquéreurs. Il sert à comprendre ce que dit l'agent et à ranger l'information dans le bon champ.

**État : à valider par l'agence.** Les termes marqués `*` n'ont pas été vérifiés dans une source lors de la recherche. Ce glossaire ne donne pas de conseil juridique ni fiscal : Jarvis ne s'en sert pas pour réciter une règle.

## Quand un terme remplit un champ

| Ce que dit l'agent | Sens | Ce que fait Jarvis |
|---|---|---|
| T1 à T6, F1 à F6 * | Nombre de pièces, cuisine et salle de bain non comptées * | Remplit `bien.pieces`. Ne déduit pas les chambres |
| T1 bis * | Une pièce avec un coin séparé * | Remplit `bien.pieces` à 1 et garde « T1 bis » dans `feature.commentaire` |
| Studio * | Une pièce principale * | Remplit `bien.pieces` à 1 |
| Duplex, triplex, souplex, loft, rez-de-jardin * | Forme d'appartement * | Remplit `bien.type_bien` à `appartement` et garde le terme dans `feature.commentaire` |
| Plain-pied, mitoyenne * | Forme de maison * | Remplit `bien.type_bien` à `maison` et garde le terme dans `feature.commentaire` |
| Surface Carrez, « 72 Carrez » | Surface privative d'un lot de copropriété | Remplit `feature.surface_carrez_m2` et demande la surface habitable. Les deux surfaces ne sont pas confondues |
| Les charges | Charges de copropriété | Remplit `bien.charges_annuelles_eur`. Si elles sont données par mois, multiplie par 12 et confirme |
| Le foncier, la taxe foncière * | Taxe foncière annuelle | Remplit `bien.taxe_fonciere_annuelle_eur` |
| Net vendeur * | Prix sans les honoraires de l'agence * | Remplit `feature.prix` et `feature.prix_base` à `net_vendeur` |
| FAI * | Prix honoraires d'agence inclus * | Remplit `feature.prix` et `feature.prix_base` à `fai` |
| DPE non fait, pas de DPE | Diagnostic non réalisé | Remplit `bien.dpe` à `non_realise` |

## Biens et surfaces

- **Monopropriété :** immeuble qui appartient à un seul propriétaire.
- **VEFA \* :** vente d'un logement sur plan, avant la fin de sa construction.
- **Surface habitable :** surface du logement retenue dans la fiche d'estimation.
- **Loi Boutin \* :** surface habitable d'un logement loué.
- **Surface au sol \* :** emprise totale, avec les parties exclues de la surface habitable.
- **Lot \* :** partie d'une copropriété, avec ses parties privatives et sa quote-part de parties communes.
- **Tantièmes \* :** quote-part d'un lot dans la copropriété.
- **Annexes \* :** cave, parking ou grenier rattachés au bien.
- **Parties privatives, parties communes :** ce qui appartient à un seul copropriétaire, ou à tous.

## Copropriété

- **Syndic :** gestionnaire de la copropriété.
- **AG, PV d'AG :** assemblée générale des copropriétaires et son procès-verbal.
- **Règlement de copropriété, EDD :** règles de l'immeuble et état descriptif de division des lots.
- **Fonds de travaux :** réserve financière de la copropriété pour ses travaux.
- **DTG :** diagnostic technique global de l'immeuble.
- **Carnet d'entretien :** suivi de l'entretien de l'immeuble.
- **Fiche synthétique :** résumé des données de la copropriété.
- **Pré-état daté, état daté :** situation financière du lot, avant le compromis puis avant l'acte.
- **Appel de fonds \* :** somme demandée aux copropriétaires par le syndic.

## Diagnostics

- **DDT :** dossier de diagnostic technique, qui regroupe les diagnostics d'une vente.
- **DPE :** diagnostic de performance énergétique, classé de A à G.
- **GES \* :** classe des émissions de gaz à effet de serre, indiquée dans le DPE.
- **Passoire thermique \* :** logement mal classé au DPE, souvent F ou G.
- **Audit énergétique :** étude demandée pour certains biens classés F ou G.
- **CREP :** constat de risque d'exposition au plomb.
- **DTA :** dossier technique amiante des parties communes.
- **Termites, mérules :** diagnostics liés à ces parasites du bois.
- **ERP :** état des risques et pollutions.
- **Assainissement non collectif :** installation d'un bien non raccordé au réseau public.
- **SPANC \* :** service public qui contrôle cet assainissement.

## Équipements

- **VMC \* :** ventilation mécanique contrôlée.
- **PAC \* :** pompe à chaleur.
- **Chaudière à condensation \* :** chaudière à meilleur rendement.
- **Fosse septique, tout-à-l'égout \* :** bien non raccordé, ou raccordé, au réseau public.

## Parcours de vente

- **Offre d'achat \* :** proposition de prix de l'acquéreur.
- **Compromis :** engagement réciproque du vendeur et de l'acquéreur.
- **Promesse unilatérale :** engagement du vendeur, avec une option laissée à l'acquéreur.
- **Condition suspensive :** événement dont dépend la vente, comme l'obtention du prêt.
- **Condition résolutoire :** événement qui annule une vente déjà conclue.
- **Indemnité d'immobilisation :** somme liée à une promesse unilatérale.
- **Délai de rétractation :** délai pendant lequel l'acquéreur peut renoncer.
- **Séquestre :** somme ou compte conservé par un tiers jusqu'à la vente.
- **Acte authentique :** acte de vente signé chez le notaire.
- **Frais de notaire :** frais payés à l'achat.

## Métier

- **ADV :** avis de valeur, estimation présentée au vendeur.
- **R1, R2 :** premier et second rendez-vous avec le vendeur.
- **Pige :** repérage des annonces de particuliers pour les contacter.
- **PAP :** vente de particulier à particulier.
- **Boîtage :** distribution de documents dans les boîtes aux lettres.
- **Rentrée de mandat :** obtention d'un mandat de vente.
- **Mandat simple, semi-exclusif, exclusif :** plusieurs agences, agence unique avec vente directe possible \*, ou agence unique.
- **Valeur vénale :** valeur estimée du bien sur le marché.
- **DVF :** base publique des ventes immobilières.
- **Contre-visite \* :** seconde visite d'un acquéreur.
- **Carte T, RSAC :** carte professionnelle de transaction et registre des agents commerciaux.

## Droit, fiscalité et urbanisme

- **Indivision :** bien détenu à plusieurs.
- **Usufruit, nue-propriété \* :** droit d'utiliser le bien, et propriété sans ce droit.
- **Servitude :** charge qui pèse sur un terrain au profit d'un autre.
- **Droit de préemption :** priorité d'achat accordée à certains organismes.
- **Plus-value immobilière :** gain réalisé à la revente.
- **TEOM \* :** taxe d'enlèvement des ordures ménagères.
- **PLU \* :** plan local d'urbanisme.
- **Certificat d'urbanisme \* :** document sur les règles applicables à un terrain.
