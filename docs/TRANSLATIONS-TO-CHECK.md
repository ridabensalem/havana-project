<!-- Written by frontend/scripts/translations-to-check.mjs. Change the text files, not this list. -->

# Translations to check

**All Arabic and French texts are drafts made by a machine.** Only the Arabic outreach page that was drawn in the design was approved, and that too as a drawing. A native speaker must read at least the sentences below before anybody uses the system in these languages. A mistake in them could harm a guest.

How to correct a text: change it in `frontend/projects/<app>/src/i18n/ar.json` or `fr.json`, then run `npm run translations` in `frontend`. Remove the `$draft` line at the top of a file when all of it has been read.

What the signs mean: `{{name}}` is filled in by the app and must stay. `{n, plural, one {…} other {…}}` holds one text for each kind of number. Arabic has six: zero, one, two, few (3 to 10), many (11 to 99) and other.

Questions for the reader:

- Arabic speaks to one man and calls a guest "he", as the approved page does. Is there a better way that is still short?
- Is "نوبة" the right word for a volunteer's shift, and "حجز" for a bed that is held for 15 minutes?
- French says "la personne" for a guest in most places. Does it sound respectful?
- The chart in the reports writes the days without their article ("خميس"), because the full names do not fit on a phone.
- The emails to volunteers are in `backend/modules/volunteers/emails.py`. The first one must say that the shift is not theirs yet. The one that asks for help at night must say that only the first person who presses the link gets the shift.

## A bed that is not confirmed

Someone waits outside, or travels through the cold, for a bed that does not exist. "Asked for", "sent", "held" and "confirmed" must be four clearly different words.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `outreach: bar.offline` | No connection. {n, plural, one {1 record waits} other {{{n}} records wait}} on this phone. | لا يوجد اتصال. {n, plural, zero {لا سجلات تنتظر} one {سجل واحد ينتظر} two {سجلان ينتظران} few {{{n}} سجلات تنتظر} many {{{n}} سجلًا تنتظر} other {{{n}} سجل تنتظر}} على هذا الهاتف. | Pas de connexion. {n, plural, one {{{n}} fiche attend} other {{{n}} fiches attendent}} sur ce téléphone. | |
| `outreach: bar.offline0` | No connection. Everything is saved here. | لا يوجد اتصال. كل شيء محفوظ هنا. | Pas de connexion. Tout est enregistré ici. | |
| `outreach: bar.sending` | Connected. Sending {n, plural, one {1 record} other {{{n}} records}}. | متصل. جارٍ إرسال {n, plural, zero {السجلات} one {سجل واحد} two {سجلين} few {{{n}} سجلات} many {{{n}} سجلًا} other {{{n}} سجل}}. | Connecté. Envoi de {n, plural, one {{{n}} fiche} other {{{n}} fiches}}. | |
| `outreach: box.bed-unsent` | Bed asked for, not sent yet | طُلب سرير، ولم يُرسل الطلب بعد | Lit demandé, pas encore envoyé | |
| `outreach: box.sentText` | Sent at {{time}}. No bed is confirmed yet | أُرسل عند {{time}}. لم يتأكد أي سرير بعد | Envoyé à {{time}}. Aucun lit n’est encore confirmé | |
| `outreach: box.change-unsent` | Your change is not sent yet | لم يُرسل تعديلك بعد | Votre modification n’est pas encore envoyée | |
| `outreach: box.confirmed` | Bed confirmed | السرير مؤكد | Lit confirmé | |
| `outreach: box.heldText` | {{site}}, bed {{bed}}, held until {{time}} | {{site}}، سرير {{bed}}، محجوز حتى {{time}} | {{site}}, lit {{bed}}, réservé jusqu’à {{time}} | |
| `outreach: box.was-held` | The bed was held until {{time}} | كان السرير محجوزًا حتى {{time}} | Le lit était réservé jusqu’à {{time}} | |
| `outreach: box.lapsed` | The bed is no longer held | لم يعد السرير محجوزًا | Le lit n’est plus réservé | |
| `outreach: box.declined` | No bed for them tonight | لا سرير له الليلة | Pas de lit pour cette personne ce soir | |
| `outreach: box.declinedText` | No shelter has one. Call the desk | لا يوجد سرير في أي مأوى. اتصل بالمكتب | Aucun centre n’en a. Appelez l’accueil | |
| `outreach: contact.wantsBed` | They want a bed tonight | يحتاج إلى سرير الليلة | Cette personne veut un lit ce soir | |
| `outreach: contact.answerLater` | The shelter answers when you are online | يردّ المأوى عندما يعود الاتصال | Le centre répond au retour de la connexion | |
| `outreach: saved.bed` | Saved, but no bed is confirmed yet | تم الحفظ، لكن لم يتأكد أي سرير بعد | Enregistré, mais aucun lit n’est encore confirmé | |
| `outreach: saved.sentBed` | Sent, but no bed is confirmed yet | أُرسل، لكن لم يتأكد أي سرير بعد | Envoyé, mais aucun lit n’est encore confirmé | |
| `outreach: saved.waitText` | Call the shelter desk or offer a ride to the nearest warm place. | اتصل بمكتب المأوى أو اعرض توصيلة إلى أقرب مكان دافئ. | Appelez l’accueil du centre ou proposez un trajet vers le lieu chaud le plus proche. | |
| `staff: beds.title.held` | Held for {{name}} | محجوز لـ {{name}} | Réservé pour {{name}} | |
| `staff: beds.title.unanswered` | Not confirmed | غير مؤكد | Pas confirmé | |
| `staff: beds.text.held` | If nobody checks in within 15 minutes of the hold, the bed is free again. | إذا لم يسجّل أحد وصوله خلال 15 دقيقة من الحجز، يصبح السرير متاحًا من جديد. | Si personne n’arrive dans les 15 minutes après la réservation, le lit redevient libre. | |
| `staff: beds.text.heldHour` | An outreach guest is on the way. If nobody checks in within 1 hour of the hold, the bed is free again. | ضيف من التواصل الميداني في الطريق. إذا لم يسجّل أحد وصوله خلال ساعة من الحجز، يصبح السرير متاحًا من جديد. | Une personne vue en maraude est en route. Si elle n’arrive pas dans l’heure après la réservation, le lit redevient libre. | |
| `staff: beds.holdEnds` | The hold ends after 15 minutes unless the guest checks in. | ينتهي الحجز بعد 15 دقيقة ما لم يسجّل الضيف وصوله. | La réservation finit après 15 minutes si la personne n’arrive pas. | |
| `staff: beds.holdEndsHour` | The hold ends after 1 hour unless the guest checks in. The outreach team sees it at once. | ينتهي الحجز بعد ساعة ما لم يسجّل الضيف وصوله. يراه فريق التواصل الميداني فورًا. | La réservation finit après 1 heure si la personne n’arrive pas. La maraude la voit tout de suite. | |
| `staff: beds.request.noBedFor` | No bed tonight for {{name}} | لا سرير الليلة لـ {{name}} | Pas de lit ce soir pour {{name}} | |
| `staff: newGuest.unanswered.title` | Not confirmed | غير مؤكد | Pas confirmé | |
| `staff: newGuest.beds.cleaning` | This bed is still being cleaned, so you cannot hold it yet. Choose another bed, or save without one and hold this bed when it is ready. | ما زال هذا السرير قيد التنظيف، فلا يمكنك حجزه بعد. اختر سريرًا آخر، أو احفظ من دون سرير واحجز هذا عندما يصبح جاهزًا. | Ce lit est encore en nettoyage, vous ne pouvez donc pas encore le réserver. Choisissez un autre lit, ou enregistrez sans lit et réservez celui-ci quand il sera prêt. | |
| `staff: newGuest.saved.held` | {{what}} is held until {{until}}. | {{what}} محجوز حتى {{until}}. | {{what}} est réservé jusqu’à {{until}}. | |
| `staff: newGuest.saved.heldMany` | {{what}} are held until {{until}}. | {{what}} محجوزة حتى {{until}}. | {{what}} sont réservés jusqu’à {{until}}. | |
| `staff: arrivals.noBed` | No bed yet | لا سرير بعد | Pas encore de lit | |
| `staff: arrivals.holdEnds` | Hold ends in {{n}} min | ينتهي الحجز {n, plural, =0 {الآن} zero {الآن} one {بعد دقيقة} two {بعد دقيقتين} few {بعد {{n}} دقائق} many {بعد {{n}} دقيقة} other {بعد {{n}} دقيقة}} | Réservé encore {{n}} min | |
| `staff: arrivals.theHoldHasEnded` | The hold has ended | انتهى الحجز | La réservation est finie | |
| `staff: arrivals.stillFree` | Someone else can take Bed {{bed}} now. If it is still free, you can check in {{name}}. | يستطيع شخص آخر الآن أن يأخذ السرير {{bed}}. إذا كان ما زال متاحًا، يمكنك تسجيل وصول {{name}}. | Quelqu’un d’autre peut maintenant prendre le lit {{bed}}. S’il est encore libre, vous pouvez enregistrer l’arrivée de {{name}}. | |
| `staff: arrivals.notFree` | Someone else has the bed now. Choose another one. | السرير الآن لشخص آخر. اختر سريرًا غيره. | Quelqu’un d’autre a maintenant ce lit. Choisissez-en un autre. | |

## Finding help tonight

Someone does not call, because they think they need papers or that the desk is closed.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `public: bed.need` | Do you need a bed tonight? | هل تحتاج إلى سرير الليلة؟ | Vous avez besoin d’un lit ce soir ? | |
| `public: bed.call` | Call | اتصل بـ | Appelez le | |
| `public: bed.anyHour` | , at any hour. No papers needed. | ، في أي ساعة. لا حاجة إلى أوراق. | , à toute heure. Aucun document n’est demandé. | |
| `outreach: pin.tryFirst` | Try again first. Then call the shelter desk and tell them whom you met and who wants a bed. | حاول مرة أخرى أولًا. ثم اتصل بمكتب المأوى وأخبرهم بمن التقيت ومن يريد سريرًا. | Réessayez d’abord. Puis appelez l’accueil du centre : dites qui vous avez rencontré et qui veut un lit. | |
| `outreach: box.callDesk` | Call the desk | اتصل بالمكتب | Appelez l’accueil | |
| `outreach: tonight.plan` | Cold night plan open, {{degrees}} by {{time}} | خطة الليلة الباردة مفتوحة، {{degrees}} عند {{time}} | Plan grand froid ouvert, {{degrees}} à {{time}} | |
| `outreach: tonight.planOnly` | Cold night plan open | خطة الليلة الباردة مفتوحة | Plan grand froid ouvert | |
| `staff: beds.coldNight` | Cold night plan open, {{temperature}} by {{time}} | خطة الليلة الباردة مفتوحة، {{temperature}} عند {{time}} | Plan grand froid ouvert, {{temperature}} à {{time}} | |
| `staff: beds.coldNightOnly` | Cold night plan open | خطة الليلة الباردة مفتوحة | Plan grand froid ouvert | |
| `staff: tonight.heading.open` | The cold night plan is open | خطة الليلة الباردة مفتوحة | Le plan grand froid est ouvert | |
| `staff: tonight.heading.closed` | The cold night plan is closed | خطة الليلة الباردة مغلقة | Le plan grand froid est fermé | |
| `staff: tonight.heading.none` | No cold night plan tonight | لا توجد خطة ليلة باردة الليلة | Pas de plan grand froid ce soir | |
| `staff: tonight.plan.opened` | Opened by the forecast at {{time}} on {{day}}. Everyone on duty was told once. | فتحتها توقعات الطقس في {{time}}، {{day}}. أُبلغ كل من في الخدمة مرة واحدة. | Ouvert par la météo à {{time}}, {{day}}. Toute l’équipe de service a été prévenue une fois. | |
| `staff: tonight.plan.openedBy` | Opened by {{name}} at {{time}} on {{day}}: “{{reason}}” Everyone on duty was told once. | فُتحت من قِبل {{name}} في {{time}}، {{day}}: «{{reason}}» أُبلغ كل من في الخدمة مرة واحدة. | Ouvert par {{name}} à {{time}}, {{day}} : « {{reason}} » Toute l’équipe de service a été prévenue une fois. | |
| `staff: tonight.plan.closed` | Closed by the forecast at {{time}} on {{day}}. The teams were told. | أغلقتها توقعات الطقس في {{time}}، {{day}}. أُبلغت الفرق. | Fermé par la météo à {{time}}, {{day}}. Les équipes ont été prévenues. | |
| `staff: tonight.plan.closedBy` | Closed early by {{name}} at {{time}} on {{day}}: “{{reason}}” The teams were told. | أُغلقت مبكرًا من قِبل {{name}} في {{time}}، {{day}}: «{{reason}}» أُبلغت الفرق. | Fermé plus tôt par {{name}} à {{time}}, {{day}} : « {{reason}} » Les équipes ont été prévenues. | |
| `staff: tonight.plan.mild` | The forecast stays above {{degrees}}. The plan opens by itself if that changes. | تبقى الحرارة المتوقعة فوق {{degrees}}. تُفتح الخطة تلقائيًا إذا تغيّر ذلك. | La météo reste au-dessus de {{degrees}}. Le plan s’ouvre tout seul si cela change. | |
| `staff: tonight.plan.soon` | The forecast goes down to {{degrees}} or less. The plan opens by itself in the next half hour. | تنخفض الحرارة المتوقعة إلى {{degrees}} أو أقل. تُفتح الخطة تلقائيًا خلال نصف ساعة. | La météo descend à {{degrees}} ou moins. Le plan s’ouvre tout seul dans la demi-heure. | |
| `staff: tonight.plan.noForecast` | There is no forecast now. Open the plan yourself if the night gets cold. | لا توجد توقعات للطقس الآن. افتح الخطة بنفسك إذا اشتد البرد. | Il n’y a pas de météo en ce moment. Ouvrez le plan vous-même si la nuit devient froide. | |
| `staff: tonight.gone.heading` | {count, plural, one {1 person was} other {{{count}} people were}} turned away tonight | رُدّ الليلة بلا سرير: {count, plural, zero {لا أحد} one {شخص واحد} two {شخصان} few {{{count}} أشخاص} many {{{count}} شخصًا} other {{{count}} شخص}} | {count, plural, one {1 personne est repartie} other {{{count}} personnes sont reparties}} sans lit ce soir | |
| `staff: tonight.gone.who` | {{name}}, at {{place}}. | {{name}}، {{place}}. | {{name}} ({{place}}). | |
| `staff: tonight.gone.refused` | No shelter had a bed for them at {{time}}. | لم يكن لدى أي مأوى سرير لهذا الشخص في {{time}}. | Aucun centre n’avait de lit pour cette personne à {{time}}. | |
| `staff: tonight.gone.planClosed` | The plan closed before they got a bed. | أُغلقت الخطة قبل أن يحصل هذا الشخص على سرير. | Le plan a fermé avant que cette personne ait un lit. | |
| `staff: tonight.gone.team` | {{team}} met them last. | آخر من التقى به: {{team}}. | {{team}} l’a vue en dernier. | |
| `staff: tonight.gone.atDoor` | {count, plural, one {1 person} other {{{count}} people}} waited at a door or on a list until the morning. | انتظر عند باب أو في قائمة حتى الصباح: {count, plural, zero {لا أحد} one {شخص واحد} two {شخصان} few {{{count}} أشخاص} many {{{count}} شخصًا} other {{{count}} شخص}}. | {count, plural, one {1 personne a attendu} other {{{count}} personnes ont attendu}} à une porte ou sur une liste jusqu’au matin. | |
| `staff: tonight.gone.help` | You can still help. Open extra beds, then ask the team to look for them. | ما زال بإمكانك المساعدة. افتح أسرّة إضافية، ثم اطلب من الفريق البحث عنهم. | Vous pouvez encore aider. Ouvrez des lits en plus, puis demandez à l’équipe de chercher ces personnes. | |
| `staff: tonight.gone.helpClosed` | You can still help. Open the plan again, then ask the team to look for them. | ما زال بإمكانك المساعدة. افتح الخطة من جديد، ثم اطلب من الفريق البحث عنهم. | Vous pouvez encore aider. Ouvrez à nouveau le plan, puis demandez à l’équipe de chercher ces personnes. | |
| `staff: tonight.remind` | Someone at {{site}} needs a bed, and no regular bed that suits them is free. {count, plural, one {1 extra bed is} other {{{count}} extra beds are}} ready, but not on the bed board. | شخص في {{site}} يحتاج إلى سرير، ولا يوجد سرير عادي مناسب متاح. الأسرّة الإضافية الجاهزة: {{count}}، لكنها ليست على لوحة الأسرّة. | Quelqu’un à {{site}} a besoin d’un lit, et aucun lit habituel qui convient n’est libre. {count, plural, one {1 lit en plus est prêt, mais pas} other {{{count}} lits en plus sont prêts, mais pas}} sur le tableau des lits. | |
| `staff: tonight.promise.heading` | Warm Night Promise | وعد الليلة الدافئة | Promesse d’une nuit au chaud | |
| `staff: tonight.promise.text` | Nobody who asks tonight is sent away without a bed or a ride to one. | لا يُرَدّ أحد يطلب المساعدة الليلة من دون سرير أو توصيلة إلى سرير. | Personne qui demande ce soir ne repart sans un lit ou un trajet vers un lit. | |
| `staff: tonight.promise.broken` | We did not keep it tonight. {count, plural, one {1 person was} other {{{count}} people were}} sent away without a bed or a ride. | لم نفِ به الليلة. رُدّ من دون سرير أو توصيلة: {count, plural, zero {لا أحد} one {شخص واحد} two {شخصان} few {{{count}} أشخاص} many {{{count}} شخصًا} other {{{count}} شخص}}. | Nous ne l’avons pas tenue ce soir. {count, plural, one {1 personne est repartie} other {{{count}} personnes sont reparties}} sans lit ni trajet. | |
| `staff: tonight.promise.moreWait` | {count, plural, one {1 more still waits} other {{{count}} more still wait}} for an answer. | وما زال ينتظر جوابًا: {count, plural, zero {لا أحد} one {شخص واحد} two {شخصان} few {{{count}} أشخاص} many {{{count}} شخصًا} other {{{count}} شخص}}. | {count, plural, one {1 autre attend} other {{{count}} autres attendent}} encore une réponse. | |
| `staff: tonight.promise.wait` | {count, plural, one {1 person still waits} other {{{count}} people still wait}} for an answer. | ما زال ينتظر جوابًا: {count, plural, zero {لا أحد} one {شخص واحد} two {شخصان} few {{{count}} أشخاص} many {{{count}} شخصًا} other {{{count}} شخص}}. | {count, plural, one {1 personne attend} other {{{count}} personnes attendent}} encore une réponse. | |
| `staff: tonight.promise.asked` | asked for a bed | طلبوا سريرًا | ont demandé un lit | |
| `staff: tonight.promise.have_bed` | {count, plural, one {has one} other {have one}} | {count, plural, zero {لديهم سرير} one {لديه سرير} two {لديهما سرير} few {لديهم سرير} many {لديهم سرير} other {لديهم سرير}} | {count, plural, one {en a un} other {en ont un}} | |
| `staff: tonight.promise.on_the_way` | on the way | في الطريق | en route | |
| `staff: tonight.promise.turned_away` | turned away | رُدّوا بلا سرير | sans lit ni trajet | |
| `staff: tonight.notToldYet` | The teams are not told yet. We keep trying. Do not close this page. | لم تُبلَّغ الفرق بعد. نواصل المحاولة. لا تغلق هذه الصفحة. | Les équipes ne sont pas encore prévenues. Nous continuons d’essayer. Ne fermez pas cette page. | |
| `staff: ride.asked` | {{place}}, asked at {{time}} | {{place}}، وقت الطلب {{time}} | {{place}}, demande à {{time}} | |
| `staff: ride.notHeld` | No bed held yet | لا يوجد سرير محجوز بعد | Pas encore de lit réservé | |
| `staff: ride.heldAt` | Bed held at {{site}} | سرير محجوز في {{site}} | Lit réservé à {{site}} | |
| `staff: ride.heldElsewhere` | Bed held at another shelter | سرير محجوز في مأوى آخر | Lit réservé dans un autre centre | |
| `staff: ride.holdsNothing` | A ride does not hold a bed. Hold one on the bed board, so that nobody else gets it. | التوصيلة لا تحجز سريرًا. احجز سريرًا على لوحة الأسرّة حتى لا يأخذه أحد غيره. | Un trajet ne réserve pas de lit. Réservez-en un sur le tableau des lits, pour que personne d’autre ne le prenne. | |
| `staff: ride.notSavedYet` | The team does not know about this ride yet. We keep trying. Do not close this page. | لا يعرف الفريق بهذه التوصيلة بعد. نواصل المحاولة. لا تغلق هذه الصفحة. | L’équipe ne connaît pas encore ce trajet. Nous continuons d’essayer. Ne fermez pas cette page. | |
| `staff: extraBeds.notOnBoard` | They are not on the bed board yet. | ليست على لوحة الأسرّة بعد. | Ils ne sont pas encore sur le tableau des lits. | |
| `staff: extraBeds.onBoard` | They are on the bed board. | هي على لوحة الأسرّة. | Ils sont sur le tableau des lits. | |
| `staff: extraBeds.until` | Staff can hold them once they are on the bed board. When the plan closes, no new guest gets one. Whoever sleeps there stays until morning. | يمكن للموظفين حجزها عندما تكون على لوحة الأسرّة. عند إغلاق الخطة لا يحصل ضيف جديد على سرير منها. من ينام هناك يبقى حتى الصباح. | L’équipe peut les réserver quand ils sont sur le tableau des lits. Quand le plan ferme, aucun nouvel hôte n’en reçoit. Qui y dort reste jusqu’au matin. | |

## Records that get lost

A worker deletes the only record of a person outside, or believes that something was saved.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `outreach: signOut.unsent` | {n, plural, one {1 record is} other {{{n}} records are}} not sent | {n, plural, zero {لا سجلات لم تُرسل} one {سجل واحد لم يُرسل} two {سجلان لم يُرسلا} few {{{n}} سجلات لم تُرسل} many {{{n}} سجلًا لم تُرسل} other {{{n}} سجل لم تُرسل}} | {n, plural, one {{{n}} fiche n’est pas envoyée} other {{{n}} fiches ne sont pas envoyées}} | |
| `outreach: signOut.lost` | If you sign out now, {n, plural, one {it is} other {they are}} lost. | إذا سجّلت الخروج الآن، {n, plural, zero {لا يضيع شيء} one {يضيع} two {يضيعان} few {تضيع} many {تضيع} other {تضيع}}. | Si vous vous déconnectez maintenant, {n, plural, one {elle est perdue} other {elles sont perdues}}. | |
| `outreach: signOut.lookFirst` | Look at them under Tonight first. They need a change from you before they can be sent. | انظر إليها أولًا في صفحة الليلة. يجب أن تعدّلها قبل إرسالها. | Regardez-les d’abord dans « Ce soir ». Vous devez les modifier avant leur envoi. | |
| `outreach: signOut.waitFirst` | Wait a moment first. This phone is sending them now. | انتظر لحظة أولًا. هذا الهاتف يرسلها الآن. | Attendez d’abord un instant. Ce téléphone les envoie maintenant. | |
| `outreach: signOut.delete` | Delete {n, plural, one {it} other {them}} and sign out | {n, plural, zero {تسجيل الخروج} one {احذفه وسجّل الخروج} two {احذفهما وسجّل الخروج} few {احذفها وسجّل الخروج} many {احذفها وسجّل الخروج} other {احذفها وسجّل الخروج}} | {n, plural, one {L’effacer} other {Les effacer}} et se déconnecter | |
| `outreach: signOut.text` | Everything is sent. Signing out deletes the records from this phone. | أُرسل كل شيء. تسجيل الخروج يحذف السجلات من هذا الهاتف. | Tout est envoyé. La déconnexion efface les fiches de ce téléphone. | |
| `outreach: pin.forgetting` | Nobody can look it up for you. If you forget it, records that are not sent are lost. | لا أحد يستطيع أن يخبرك به. إذا نسيته، تضيع السجلات التي لم تُرسل. | Personne ne peut le retrouver pour vous. Si vous l’oubliez, les fiches non envoyées sont perdues. | |
| `outreach: pin.lost` | {n, plural, one {1 record is not sent. Without the PIN it is} other {{{n}} records are not sent. Without the PIN they are}} lost. | {n, plural, zero {لا سجلات لم تُرسل. من دون الرمز لا يضيع شيء} one {سجل واحد لم يُرسل. من دون الرمز يضيع} two {سجلان لم يُرسلا. من دون الرمز يضيعان} few {{{n}} سجلات لم تُرسل. من دون الرمز تضيع} many {{{n}} سجلًا لم تُرسل. من دون الرمز تضيع} other {{{n}} سجل لم تُرسل. من دون الرمز تضيع}}. | {n, plural, one {{{n}} fiche n’est pas envoyée. Sans le code PIN, elle est perdue} other {{{n}} fiches ne sont pas envoyées. Sans le code PIN, elles sont perdues}}. | |
| `outreach: pin.startAgain` | Starting again deletes everything the app keeps on this phone. You need a connection to sign in. | البدء من جديد يحذف كل ما يحفظه التطبيق على هذا الهاتف. تحتاج إلى اتصال لتسجيل الدخول. | Recommencer efface tout ce que l’application garde sur ce téléphone. Il faut une connexion pour se connecter. | |
| `outreach: pin.delete` | Delete and start again | احذف وابدأ من جديد | Effacer et recommencer | |
| `staff: arrivals.notSavedYet` | Not saved yet. We try again when the connection is back. | لم يُحفظ بعد. نحاول مرة أخرى عندما يعود الاتصال. | Pas encore enregistré. Nous réessayons au retour de la connexion. | |
| `staff: cases.notSavedYet` | Not saved yet | لم يُحفظ بعد | Pas encore enregistré | |
| `staff: cases.problem.changed_meanwhile` | A colleague changed this meanwhile. Your change was not saved. Open the page again to see the new version. | غيّر زميل هذا في هذه الأثناء. لم يُحفظ تغييرك. افتح الصفحة من جديد لترى النسخة الجديدة. | Un collègue a modifié ceci entre-temps. Votre modification n’est pas enregistrée. Rouvrez la page pour voir la nouvelle version. | |
| `staff: cases.problem.refused` | This was not saved. Open the page again and look. | لم يُحفظ هذا. افتح الصفحة من جديد وانظر. | Ceci n’est pas enregistré. Rouvrez la page et regardez. | |

## Consent and who can read something

A guest agrees to something they did not mean, or tells us something they would have kept to themselves. These sentences are read aloud. "No" must stay as easy as "yes".

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `staff: newGuest.consent.heading` | What the guest agrees to share | ما يوافق الضيف على مشاركته | Ce que la personne accepte de partager | |
| `staff: newGuest.consent.hint` | Read each one aloud. Saying no never costs a bed. | اقرأ كل بند بصوت مسموع. الرفض لا يحرم أحدًا من سرير أبدًا. | Lisez chaque ligne à voix haute. Dire non ne coûte jamais un lit. | |
| `staff: newGuest.consent.what.bed_and_stay_dates` | Bed and stay dates | السرير وتواريخ الإقامة | Lit et dates de séjour | |
| `staff: newGuest.consent.what.food_needs_without_name` | Food needs, without a name | احتياجات الطعام، من دون اسم | Besoins alimentaires, sans nom | |
| `staff: newGuest.consent.what.health_details` | Health details | تفاصيل صحية | Détails de santé | |
| `staff: newGuest.consent.who.our_shelters` | {n, plural, =1 {With our shelter} =3 {With our three shelters} other {With our {{n}} shelters}} | {n, plural, zero {مع ملاجئنا} one {مع مأوانا} two {مع مأوَيَينا} few {مع ملاجئنا الـ{{n}}} many {مع ملاجئنا الـ{{n}}} other {مع ملاجئنا الـ{{n}}}} | {n, plural, =1 {Avec notre centre} =3 {Avec nos trois centres} one {Avec notre centre} other {Avec nos {{n}} centres}} | |
| `staff: newGuest.consent.who.kitchen` | With the kitchen | مع المطبخ | Avec la cuisine | |
| `staff: newGuest.consent.who.partner_clinic` | With the partner clinic | مع العيادة الشريكة | Avec la clinique partenaire | |
| `staff: newGuest.consent.notShared` | Not shared | لا تُشارَك | Pas partagé | |
| `staff: arrivals.food.agrees` | {{name}} agrees that the kitchen counts this, without a name | يوافق {{name}} على أن يحسب المطبخ هذا، من دون اسم | {{name}} accepte que la cuisine compte ceci, sans nom | |
| `staff: cases.onlyTeamReads` | Only {{names}} can read these. Older versions are kept. | لا يقرأ هذه إلا {{names}}. تُحفظ النسخ السابقة. | Seules ces personnes peuvent les lire : {{names}}. Les anciennes versions sont gardées. | |
| `staff: cases.teamCanAlwaysRead` | Only the case team can always read these. Older versions are kept. | فريق الملف وحده يستطيع قراءتها دائمًا. تُحفظ النسخ السابقة. | Seule l’équipe du dossier peut toujours les lire. Les anciennes versions sont gardées. | |
| `staff: cases.noteHint` | Write what {{name}} said or agreed to. {{name}} may ask to read it. | اكتب ما قاله {{name}} أو وافق عليه. يحق لـ {{name}} أن يطلب قراءتها. | Écrivez ce que {{name}} a dit ou accepté. {{name}} peut demander à la lire. | |
| `staff: cases.agreesCopy` | {{name}} agrees that we keep a copy | يوافق {{name}} على أن نحتفظ بنسخة | {{name}} accepte que nous gardions une copie | |
| `staff: cases.agreesShare` | {{name}} agrees that we share this | يوافق {{name}} على أن نشارك هذا | {{name}} accepte que nous partagions ceci | |
| `staff: cases.onlyWhatTheyNeed` | Write only what they need. Do not copy private notes. | اكتب ما يحتاجون إليه فقط. لا تنسخ الملاحظات الخاصة. | Écrivez seulement ce qu’il leur faut. Ne copiez pas les notes privées. | |
| `staff: guestData.theirsHint` | A guest may ask what we know about them, and may ask us to delete it. They need no reason. | يحق للضيف أن يسأل عما نعرفه عنه، وأن يطلب حذفه. لا يحتاج إلى سبب. | Une personne peut demander ce que nous savons sur elle, et demander de le supprimer. Elle n’a pas besoin de raison. | |
| `staff: guestData.file.consent` | What you agreed to share | ما وافقت على مشاركته | Ce que vous avez accepté de partager | |
| `staff: guestData.file.yes` | {{day}}: yes to {{what}}, {{who}}. {{until}} | {{day}}: نعم لـ {{what}}، {{who}}. {{until}} | {{day}} : oui à {{what}}, {{who}}. {{until}} | |
| `staff: guestData.file.no` | {{day}}: no to {{what}}, {{who}}. | {{day}}: لا لـ {{what}}، {{who}}. | {{day}} : non à {{what}}, {{who}}. | |
| `staff: guestData.file.notHere` | Private notes, referrals and copies of papers are with your case team. Ask them for those. A stay at a shelter with a secret address is not on this page. Ask that shelter. | الملاحظات الخاصة والإحالات ونسخ الأوراق لدى فريق ملفك. اطلبها منهم. الإقامة في مأوى عنوانه سري ليست في هذه الصفحة. اسأل ذلك المأوى. | Les notes privées, les orientations et les copies de papiers sont chez l’équipe de votre dossier. Demandez-les-lui. Un séjour dans un centre à l’adresse secrète n’est pas sur cette page. Demandez à ce centre. | |
| `public: form.privacy` | We use your name and email only for your shifts. We delete them 30 days after your last one. | نستخدم اسمك وبريدك من أجل نوباتك فقط. ونحذفهما بعد 30 يومًا من آخر نوبة لك. | Votre nom et votre e-mail servent seulement pour vos services. Nous les effaçons 30 jours après le dernier. | |
| `public: gift.text` | Type the number on your receipt to see what it paid for. We never show who received it. | اكتب الرقم المكتوب على إيصالك لترى ما دفع ثمنه. لا نقول أبدًا من حصل عليه. | Tapez le numéro de votre reçu pour voir ce qu’il a payé. Nous ne montrons jamais qui l’a reçu. | |
| `public: mine.key` | Keep the link from our email. It is your key to this page, so do not share it. | احتفظ بالرابط من رسالتنا. هو مفتاحك إلى هذه الصفحة، فلا تشاركه مع أحد. | Gardez le lien de notre e-mail. C’est votre clé pour cette page, alors ne le partagez pas. | |
| `public: given.keep` | Write it down or take a picture. We have no name or email of you, so we cannot send it again. | اكتبه أو التقط صورة له. ليس لدينا اسمك ولا بريدك الإلكتروني، لذلك لا نستطيع إرساله مرة أخرى. | Notez-le ou prenez-le en photo. Nous n’avons ni votre nom ni votre e-mail, donc nous ne pouvons pas le renvoyer. | |
| `public: giveMoney.number` | You get a receipt number. We need no name. | تحصل على رقم إيصال. لا نحتاج إلى اسم. | Vous recevez un numéro de reçu. Pas besoin de nom. | |

## Food that can make someone ill

The kitchen cooks the wrong meal. The words for nuts and for diabetes matter most.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `staff: foodNeed.no_pork` | No pork | بلا لحم خنزير | Sans porc | |
| `staff: foodNeed.vegetarian` | Vegetarian | نباتي | Végétarien | |
| `staff: foodNeed.diabetes` | Suitable for diabetes | مناسب لمرض السكري | Adapté au diabète | |
| `staff: foodNeed.no_nuts` | No nuts | بلا مكسرات | Sans fruits à coque | |
| `staff: foodNeed.soft_food` | Soft food | طعام طري | Nourriture molle | |
| `staff: kitchen.few.heading` | Few guests tonight | ضيوف قليلون الليلة | Peu de monde ce soir | |
| `staff: kitchen.few.cook` | Cook one meal that everyone can eat: | اطبخ وجبة واحدة يستطيع الجميع أكلها: | Cuisinez un seul repas que tout le monde peut manger : | |
| `staff: kitchen.few.noMeat` | no meat and no nuts | بلا لحم وبلا مكسرات | sans viande et sans fruits à coque | |
| `staff: kitchen.few.diabetes` | suitable for diabetes | مناسبة لمرض السكري | adapté au diabète | |
| `staff: kitchen.few.soft` | some of it soft | وجزء منها طري | une partie bien molle | |
| `staff: kitchen.few.why` | With fewer than 10 guests, a number could show whose need it is. This list is always the same. | مع أقل من 10 ضيوف، قد يكشف رقم لمن الاحتياج. هذه القائمة هي نفسها دائمًا. | Avec moins de 10 personnes, un nombre pourrait montrer à qui est un besoin. Cette liste est toujours la même. | |
| `staff: arrivals.food.what` | What does {{name}} need? | إلى ماذا يحتاج {{name}}؟ | De quoi {{name}} a besoin ? | |

## A secret address

Someone writes down where a protected shelter is.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `staff: beds.protected` | Protected, address hidden | مأوى محمي، العنوان مخفي | Centre protégé, adresse cachée | |
| `staff: shelters.secret` | Secret address | عنوان سري | Adresse secrète | |
| `staff: shelters.isSecret` | This shelter has a secret address | عنوان هذا المأوى سري | L’adresse de ce centre est secrète | |
| `staff: tonight.shelter.protected` | Protected, address hidden | محمي، العنوان مخفي | Protégé, adresse cachée | |
| `staff: ride.protected` | For a protected shelter, call them. They agree on a safe place to meet. | للمأوى المحمي، اتصل به. يتفق معك على مكان آمن للقاء. | Pour un centre protégé, appelez-le. Convenez ensemble d’un lieu de rencontre sûr. | |
| `staff: shelters.isSecretHint` | It never appears on the public site. | لا يظهر أبدًا على الموقع العام. | Il n’apparaît jamais sur le site public. | |
| `staff: shelters.noAddress` | We never write down an address | لا نكتب العنوان أبدًا | Nous n’écrivons jamais d’adresse | |
| `staff: shelters.notPublic` | A shelter with a secret address never appears on the public site. | المأوى الذي عنوانه سري لا يظهر أبدًا على الموقع العام. | Un centre à l’adresse secrète n’apparaît jamais sur le site public. | |
| `staff: volunteers.protected` | This shelter has a secret address, so it cannot publish shifts. | عنوان هذا المأوى سري، فلا يستطيع نشر نوبات. | L’adresse de ce centre est secrète, il ne peut donc pas publier de services. | |
| `staff: volunteers.publicHint` | The shift appears on the public site with the name of your shelter. Never write anything about a guest. | تظهر النوبة على الموقع العام مع اسم مأواك. لا تكتب أبدًا شيئًا عن ضيف. | Le service apparaît sur le site public avec le nom de votre centre. N’écrivez jamais rien sur une personne accueillie. | |

## Two people, or one

Two guests are linked as one, or a record is deleted for good.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `staff: newGuest.match.heading` | This may be someone we already know | قد يكون هذا شخصًا نعرفه | Nous connaissons peut-être déjà cette personne | |
| `staff: newGuest.match.name` | “{{name}}” | “{{name}}” | « {{name}} » | |
| `staff: newGuest.match.born` | born {{year}} | مولود في {{year}} | naissance en {{year}} | |
| `staff: newGuest.match.bornAbout` | born about {{year}} | مولود نحو {{year}} | naissance vers {{year}} | |
| `staff: newGuest.match.speaks` | speaks {{language}} | يتحدث {{language}} | parle {{language}} | |
| `staff: newGuest.match.waiting` | Waiting for a bed here now. | ينتظر سريرًا هنا الآن. | Attend un lit ici en ce moment. | |
| `staff: newGuest.match.staying` | Has a bed here now. | لديه سرير هنا الآن. | A un lit ici en ce moment. | |
| `staff: newGuest.match.lastStay` | Last stayed at {{site}} on {{day}}. | آخر إقامة له في {{site}} يوم {{day}}. | Dernier séjour à {{site}} le {{day}}. | |
| `staff: newGuest.match.reason.name_same` | the name is the same | الاسم نفسه | le nom est le même | |
| `staff: newGuest.match.reason.name_sounds_the_same` | the name sounds the same | الاسم يُنطق بالطريقة نفسها | le nom se prononce pareil | |
| `staff: newGuest.match.reason.name_similar` | the name is similar | الاسم متشابه | le nom se ressemble | |
| `staff: newGuest.match.reason.birth_year_same` | the birth year is the same | سنة الميلاد نفسها | l’année de naissance est la même | |
| `staff: newGuest.match.reason.birth_year_close` | the birth year is close | سنة الميلاد قريبة | l’année de naissance est proche | |
| `staff: newGuest.match.same` | Same person | الشخص نفسه | Même personne | |
| `staff: newGuest.match.different` | Different person | شخص آخر | Autre personne | |
| `staff: newGuest.match.askFirst` | Ask the guest first. A merge can be undone later. | اسأل الضيف أولًا. يمكن التراجع عن الدمج لاحقًا. | Demandez d’abord à la personne. On peut annuler le lien plus tard. | |
| `staff: newGuest.match.linked` | Linked to {{name}}’s earlier record. | رُبط بسجل سابق لـ {{name}}. | Relié à l’ancienne fiche de {{name}}. | |
| `staff: newGuest.match.separate` | Saved as a different person. | حُفظ كشخص آخر. | Enregistré comme une autre personne. | |
| `staff: newGuest.match.undo` | Undo | تراجع | Annuler | |
| `staff: newGuest.saved.done` | The link is undone. {{name}} and {{other}} are two guests again. | أُلغي الربط. {{name}} و{{other}} ضيفان من جديد. | Le lien est annulé. {{name}} et {{other}} sont de nouveau deux personnes. | |
| `staff: newGuest.saved.refused` | We could not undo the link. Someone may have changed it. | لم نستطع إلغاء الربط. ربما غيّره شخص آخر. | Nous n’avons pas pu annuler le lien. Quelqu’un l’a peut-être modifié. | |
| `staff: guestData.deleteQuestion` | Delete everything about {{name}}? | هل تحذف كل شيء عن {{name}}؟ | Tout supprimer sur {{name}} ? | |
| `staff: guestData.deleteWhat` | We delete the guest, the stays, the case plan, the notes and the papers. This cannot be undone. | نحذف الضيف والإقامات والخطة والملاحظات والأوراق. لا يمكن التراجع عن هذا. | Nous supprimons la personne, les séjours, le projet, les notes et les papiers. On ne peut pas revenir en arrière. | |
| `staff: guestData.noUndo` | This cannot be undone. | لا يمكن التراجع عن هذا. | On ne peut pas revenir en arrière. | |
| `staff: cases.deleteHint` | Delete it for good? Nobody can bring it back. | هل تحذفها نهائيًا؟ لا أحد يستطيع إعادتها. | Le supprimer pour toujours ? Personne ne pourra le récupérer. | |
| `staff: cases.deleteForGood` | Delete for good | احذف نهائيًا | Supprimer pour toujours | |
| `outreach: compare.heading` | Which one is right? | أيهما الصحيح؟ | Quelle version est la bonne ? | |
| `outreach: compare.intro` | You and someone else changed {{name}}. Both versions are safe. | عدّلت أنت وشخص آخر {{name}}. النسختان محفوظتان. | Vous et quelqu’un d’autre avez modifié {{name}}. Les deux versions sont en sécurité. | |
| `outreach: compare.mine` | On this phone | على هذا الهاتف | Sur ce téléphone | |
| `outreach: compare.theirs` | From {{team}} | من {{team}} | De {{team}} | |
| `outreach: compare.theirsAlone` | From someone else | من شخص آخر | De quelqu’un d’autre | |
| `outreach: compare.name` | Name: | الاسم: | Nom : | |
| `outreach: compare.where` | Where: | المكان: | Lieu : | |
| `outreach: compare.gave` | Gave: | قُدّم له: | Donné : | |
| `outreach: compare.nothing` | Nothing | لا شيء | Rien | |
| `outreach: compare.bed` | Bed tonight: | سرير الليلة: | Lit ce soir : | |
| `outreach: compare.yes` | Yes | نعم | Oui | |
| `outreach: compare.no` | No | لا | Non | |
| `outreach: compare.you` | You, {{time}} | أنت، {{time}} | Vous, {{time}} | |
| `outreach: compare.by` | {{name}}, {{time}} | {{name}}، {{time}} | {{name}}, {{time}} | |
| `outreach: compare.keep` | Keep this one | احتفظ بهذه | Garder celle-ci | |
| `outreach: compare.stays` | The other version stays in the history of this record. | تبقى النسخة الأخرى في تاريخ هذا السجل. | L’autre version reste dans l’historique de cette fiche. | |
| `outreach: compare.done` | Nothing to choose here any more. | لم يعد هنا ما تختاره. | Il n’y a plus rien à choisir ici. | |

## A home, and who pays the rent

A guest believes that a home is theirs when nobody said yes, or that we pay longer than we do.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `staff: homes.decidesHint` | Nobody has to take a home, and saying no changes nothing about the bed. | لا أحد مجبر على قبول بيت، ورفضه لا يغير شيئًا في أمر السرير. | Personne n’est obligé de prendre un logement, et dire non ne change rien pour le lit. | |
| `staff: homes.line.visits` | Visits on {{day}}. No application sent yet | الزيارة في {{day}}. لم يُرسل طلب بعد | Visite le {{day}}. Pas encore de demande envoyée | |
| `staff: homes.line.visited` | Visited on {{day}}. No application sent yet | تمت الزيارة في {{day}}. لم يُرسل طلب بعد | Visite faite le {{day}}. Pas encore de demande envoyée | |
| `staff: homes.line.none` | No visit planned. No application sent yet | لا زيارة مقرَّرة. لم يُرسل طلب بعد | Pas de visite prévue. Pas encore de demande envoyée | |
| `staff: homes.line.sent` | The application was sent on {{day}}. No answer yet | أُرسل الطلب في {{day}}. لا رد بعد | La demande est partie le {{day}}. Pas encore de réponse | |
| `staff: homes.line.yes` | The landlord said yes on {{day}} | وافق المؤجر في {{day}} | Le propriétaire a dit oui le {{day}} | |
| `staff: homes.yesHint` | {{name}} can move in. Next, plan the day | يمكن أن ينتقل {{name}} إليه. بعد ذلك حدد اليوم | {{name}} peut s’installer. Ensuite, fixez le jour | |
| `staff: homes.problem.not_accepted` | The landlord has not accepted this application, so nobody can move in. | لم يقبل المؤجر هذا الطلب، لذلك لا يمكن لأحد أن ينتقل إليه. | Le propriétaire n’a pas accepté cette demande, donc personne ne peut s’installer. | |
| `staff: homes.otherSent` | An application was sent on {{day}}. You cannot see who it is | أُرسل طلب في {{day}}. لا يمكنك أن ترى من هو | Une demande est partie le {{day}}. Vous ne pouvez pas voir qui c’est | |
| `staff: moveIn.pays` | {{name}} pays {{part}} a month until {{day}}, and {{rent}} after that. | يدفع {{name}} {{part}} في الشهر حتى {{day}}، ثم {{rent}} بعد ذلك. | {{name}} paie {{part}} par mois jusqu’au {{day}}, puis {{rent}}. | |
| `staff: moveIn.paysAll` | {{name}} pays {{rent}} a month. Leave the help empty if there is none. | يدفع {{name}} {{rent}} في الشهر. اترك المساعدة فارغة إن لم توجد. | {{name}} paie {{rent}} par mois. Laissez l’aide vide s’il n’y en a pas. | |
| `staff: moveIn.onlyYesHint` | A guest can move in only when the landlord accepted the application. | يمكن للضيف أن ينتقل فقط عندما يقبل المؤجر الطلب. | Une personne peut s’installer seulement quand le propriétaire a accepté la demande. | |
| `staff: moveIn.bed` | The bed at the shelter stays theirs until someone checks them out. | يبقى سرير الضيف في المأوى له حتى يسجل أحد خروجه. | Le lit au centre reste le sien jusqu’à ce que quelqu’un note son départ. | |
| `staff: atHome.hint.home` | All is well | كل شيء بخير | Tout va bien | |
| `staff: atHome.hint.needs_help` | Say below what is needed | اكتب في الأسفل ما المطلوب | Dites plus bas ce qu’il faut | |
| `staff: atHome.hint.moved_out` | Rent help stops on that day | تتوقف مساعدة الإيجار في ذلك اليوم | L’aide au loyer s’arrête ce jour-là | |
| `staff: atHome.wePay` | We pay {{part}} of {{rent}} a month, until {{day}}. | ندفع {{part}} من {{rent}} في الشهر، حتى {{day}}. | Nous payons {{part}} sur {{rent}} par mois, jusqu’au {{day}}. | |
| `staff: atHome.helpFrom` | It counts from today. What we paid before stays as it was. | يسري من اليوم. ما دفعناه من قبل يبقى كما هو. | Cela compte à partir d’aujourd’hui. Ce que nous avons déjà payé ne change pas. | |
| `staff: guestData.file.home` | {{address}}, from {{from}}. Rent: {{rent}} a month. | {{address}}، من {{from}}. الإيجار: {{rent}} في الشهر. | {{address}}, à partir du {{from}}. Loyer : {{rent}} par mois. | |
| `staff: guestData.file.homeHelp` | We paid {{part}} a month until {{day}}. | دفعنا {{part}} في الشهر حتى {{day}}. | Nous avons payé {{part}} par mois jusqu’au {{day}}. | |

## Money that people give

Someone thinks that they gave real money, or that the receipt counts for their taxes.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `public: giveMoney.test` | This is a test. | هذه تجربة. | Ceci est un test. | |
| `public: giveMoney.testHint` | No money moves, and no card is asked for. | لا ينتقل أي مال، ولا نطلب بطاقة. | Aucun argent ne bouge, et aucune carte n’est demandée. | |
| `public: giveMoney.pay` | You pay on the page of the payment company. We never see your card. | تدفع على صفحة شركة الدفع. لا نرى بطاقتك أبدًا. | Vous payez sur la page de la société de paiement. Nous ne voyons jamais votre carte. | |
| `public: given.proof` | {{money}}, given on {{day}} to Havana Home Residence. This is a test, so it is no proof for the tax office. | {{money}}، قُدّمت في {{day}} إلى Havana Home Residence. هذه تجربة، لذلك لا تصلح إثباتًا لدى الضرائب. | {{money}}, donnés le {{day}} à Havana Home Residence. Ceci est un test, donc ce n’est pas une preuve pour les impôts. | |
| `public: gift.left` | {{money}} {n, plural, one {is} other {are}} not used yet. {n, plural, one {It} other {They}} will buy what runs low next. | {{money}} لم {n, plural, zero {تُستعمل} one {تُستعمل} two {تُستعمل} few {تُستعمل} many {تُستعمل} other {تُستعمل}} بعد. ستشتري ما ينقص بعد ذلك. | {{money}} {n, plural, one {n’est pas encore utilisé} other {ne sont pas encore utilisés}}. {n, plural, one {Il servira} other {Ils serviront}} à acheter ce qui manquera ensuite. | |
| `public: gift.partOf` | Part of {{what}}, {{money}} | جزء من {{what}}، {{money}} | Une partie de {{what}}, {{money}} | |

## Emergency access

Someone opens a private case without understanding that the reason is recorded and the manager is told.

| Where | English | Arabic | French | Correct? |
| --- | --- | --- | --- | --- |
| `staff: cases.needsReason` | Anyone else needs a written reason, and the manager is told at once. | أي شخص آخر يحتاج إلى سبب مكتوب، ويُبلَّغ المدير فورًا. | Toute autre personne doit écrire une raison, et le responsable est prévenu tout de suite. | |
| `staff: cases.recorded` | This is recorded | هذا يُسجَّل | Ceci est noté | |
| `staff: cases.recordedHint` | The manager and the case team see your name and your reason at once. You can read the case for one hour, but not change it. | يرى المدير وفريق الملف اسمك وسببك فورًا. يمكنك قراءة الملف ساعة واحدة، لكن لا يمكنك تغييره. | Le responsable et l’équipe du dossier voient tout de suite votre nom et votre raison. Vous pouvez lire le dossier pendant une heure, mais pas le modifier. | |
| `staff: cases.openForHour` | Open for one hour | افتح لمدة ساعة | Ouvrir pour une heure | |
| `staff: cases.emergency.reason` | Write why you need it, in a few words | اكتب في بضع كلمات لماذا تحتاج إليه | Écrivez en quelques mots pourquoi vous en avez besoin | |
