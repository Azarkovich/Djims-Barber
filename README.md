# Djims 

Site web pour gérer les rendez-vous de Djimmy.

## Fonctionnalités 

À compléter :
- Page d'accueil (Peut-être faire un site vitrine avec quelques photos de son travail)
- Page admin pour qu'il consulte les rdv et mette ses disponibilités. 
- Calendrier de ses disponibilités (il mettra des dates en lignes et les clients se baseront dessus pour réserver)
- Formulaire pour les clients ( nom - prenom - numéro de téléphone, 
    lorsqu'un client book une date, Ils reçoivent un message (utilisateur et admin) - éventuellement mettre un message de rappel la veille de la date de rendez-vous pour le clietn - un récapitulatif des rdv pour l'admin).

3 choses à modéliser: 
- L'admin (id, usernamen hashed_password, created_at)
- Les disponibiltés (id, state, start_time, end_time, created_at)
- Les réservations (id, slot_id, first_name, last_name, phone, created_at, reminder_sent)
