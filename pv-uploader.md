# PV Uploader

Een script dat elke 5 minuten mijn ZeverSolar-omvormers uitleest, gegevens optelt en verstuurt naar PVOutput 

## ZeverSolar

Cloud-oplossing bestaat niet meer. 

* Lokaal hebben ze een IP-adres, maar zorg dat dit IP-adres vaststaat door DHCP-instellingen te wijzigen in de router. Deco? 
* De tweede omvormer moet nog op het netwerk. 


## Raspberry PI 4

* Is al een tijdje niet bijgewerkt, dus ik wil hem opnieuw flashen met een OS.
* Moet Python 3 hebben. Verder nog iets? 
* Zorg dat het script elke 5 minuten wordt gedraaid vanuit de systemd-timer. 

## Upload script

Waarschijnlijk iets in Python. 

* Is de `zever_local` implementatie voldoende? Klopt die spec met mijn output? 
* Upload naar PVOutput via AddStatusService (https://pvoutput.org/help/api_specification.html#add-status-service)
* Zorg dat de PVOutput `api_key` en `system_id` en `inverter_ips` (lijst van IP-adressen) in een los config.ini-bestand staan dat alleen de huidige gebruiker kan lezen. 
* Het script moet uitgaan van meerdere omvormers die elke een eigen IP-adres hebben. 

Als de zon niet schijnt, is de omvormer niet bereikbaar op z'n IP-adres. Dat is een valide situatie, maar geen valide meting: die moet dus niet worden geregistreerd. Wat wél tot error-logging moet leiden is wanneer niet alle omvormers beschikbaar zijn. 
Dus: geen bereikbaar: is oke, geen meting. 
1 bereikbaar: niet oke, geen meting. 
alle bereikbaar: is oke, wel een meting. 

