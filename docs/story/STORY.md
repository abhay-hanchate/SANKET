# Goldline demo story

Two real-looking cases run through the actual app. Every screenshot comes from the running system: live GraphHopper routing on OpenStreetMap, live TomTom traffic, and the real hospital list. Only the ambulance's GPS position was simulated, at real Mumbai addresses.

- **Case A (the happy path):** a stroke patient, a man over 60, picked up at Shivaji Park, Dadar. His family speaks Hindi.
- **Case B (the hospital says no):** a trauma patient, a woman aged 18–39, picked up in Bandra West. Her family speaks Marathi.

One slide per screenshot. Each slide has a title, what is on screen, and the line to say.

---

## 1. The promise
![](01-home.png)
**Goldline: the golden hour, routed.** The home screen shows live numbers from the system (cases on the road, hospitals on the map, trust score) and one entry point per role.
> "In a stroke or major injury, the first hour decides the outcome. Goldline makes sure that hour isn't spent driving to the wrong hospital."

## 2. A call comes in
![](02-A-new-case-form.png)
The dispatcher logs the case in a few taps: condition, age band, sex, and the family's language. The pickup point comes from the device's GPS.
> "No patient name, ever. The case gets a short token, and vitals that weren't measured are saved as unknown, not guessed."

## 3. The right hospital, not just the nearest
![](03-A-ranked-hospitals.png)
Hospitals are ranked by whether they can treat a **stroke** (CT scan plus clot-busting, each backed by a source) and by drive time from live traffic. The screen even warns that a clinic 2 minutes closer has no confirmed stroke capability.
> "The nearest building with 'hospital' on the sign is often the wrong one. Goldline sends the patient to Hinduja, 1.4 km away, because it's confirmed to treat strokes."

## 4. The hospital gets 90 seconds to answer
![](04-A-hospital-hold-request.png)
The emergency desk sees the case and its details, with a countdown. No answer counts as no.
> "We don't wait on phone calls. The hospital has 90 seconds to say yes or no."

## 5. The ambulance never waits
![](05-A-driver-route-before-answer.png)
The driver already has the destination, turn-by-turn directions and the distance left, while the hospital's status still says "Waiting for hospital".
> "This is our Never-Wait rule: the ambulance starts driving immediately. Asking the hospital happens alongside, never before."

## 6. The hospital says yes and gets ready
![](06-A-hospital-accepted-incoming.png)
After Accept, the desk sees a live arrival time from the ambulance's real position, plus a readiness checklist for strokes: call the stroke code, hold the CT scanner.
> "The team is waiting at the door when the ambulance pulls in."

## 7. The crew sees the confirmation
![](07-A-driver-hospital-ready.png)
The driver's badge turns green: **Hospital confirmed**.

## 8. The family knows, in their own language
![](08-A-family-phone-hindi.png)
The family gets an SMS link. The page opens in Hindi and shows the hospital, the arrival time, directions in Maps and what to bring. It never shows the diagnosis.
> "Families usually chase the ambulance or call around. Here they know where to go and when."

## 9. The patient gets worse: 3 taps
![](09-A-driver-condition-update.png)
The crew sends a condition update in three taps (condition, then better / same / worse, then send) without stopping.

## 10. The hospital sees it instantly
![](10-A-hospital-sees-crew-update.png)
"Crew update: Stroke · Worse" appears live on the hospital screen.

## 11. The control room sees everything
![](11-A-dispatcher-desk.png)
The map shows all 1,570 hospitals, flood spots with live rain levels, and tunnels where the signal may drop. The active cases are on the right.
> "Flooding isn't a setting you switch on. When live rain crosses the threshold, routes avoid flooded spots automatically."

---

## 12. Case B: the hospital says no
![](12-B-hospital-decline-reason.png)
For case B, the first choice (Lilavati) declines with a reason: **No bed**.

## 13. Re-routed at once
![](13-B-driver-rerouted-to-standby.png)
The driver immediately sees "Re-routed: Lilavati said no (No bed). Now go to P D Hinduja." A standby hospital was already lined up, so a new route appears straight away.
> "A 'no' costs seconds, not minutes. The ambulance never turns around and waits."

## 14. The dispatcher sees the switch
![](14-B-dispatcher-sees-switch.png)
The case card shows the switch and the reason, live. The family's SMS is re-sent in Marathi.

---

## 15. Arrival
![](15-A-driver-arrived.png)
The crew taps **Arrived** at the hospital (0 m left). Goldline records the time and tells the family.

## 16. Every message, logged
![](16-messages-log.png)
Every SMS Goldline would send, in Hindi, Marathi or English, with a phone preview. The MVP has no SMS provider, so messages are only logged, and no phone number is collected.

## 17. Did the hospital keep its word?
![](17-trust-dashboard.png)
The trust dashboard shows **claims vs. reality**. A hospital's "yes" counts as kept only when the ambulance actually got in. The counts are always shown next to the score, so one case can't masquerade as a trend. 1 of 2 cases had to try a second hospital.
> "Over time this shows which hospitals' yes you can rely on, and that is how the system gets smarter."

---

### Known gaps to mention honestly
- The family page doesn't yet change to "arrived" after the crew taps Arrived (the SMS is logged).
- Many hospitals have no address or phone in open data, so the page shows "unknown".
- Offline mode and voice notes are planned, not built.

### Reproduce
The screenshots were produced by a Playwright script against a fresh database. Steps: create the case, the hospital answers, the driver taps, then arrival.
