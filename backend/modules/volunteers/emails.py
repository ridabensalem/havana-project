"""The emails to volunteers, in the languages of the public site.

The Arabic and French texts are drafts. `docs/TRANSLATIONS-TO-CHECK.md` lists what a native
speaker must read first.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Texts:
    shift_subject: str
    shift_text: str
    own_subject: str
    own_text: str
    cancelled_subject: str
    cancelled_text: str
    offer_subject: str
    offer_text: str


EMAILS = {
    "en": Texts(
        shift_subject="Your shift is waiting for you",
        shift_text=(
            "Hello,\n\nYou want to take this shift: {shift}. It is not yours yet.\n"
            "Press this link within one hour:\n\n{link}\n\n"
            "Keep the link. It opens your shifts, so do not share it.\n"
            "Was it not you? Then you do not need to do anything.\n\nHavana Home Residence\n"
        ),
        own_subject="Your shifts",
        own_text="Hello,\n\nThis link opens your shifts:\n\n{link}\n\nDo not share it.\n",
        cancelled_subject="Your shift is cancelled",
        cancelled_text=(
            "Hello,\n\nThis shift is cancelled: {shift}. You do not need to come.\n"
            "Thank you for your help.\n\nHavana Home Residence\n"
        ),
        offer_subject="Can you help us at night?",
        offer_text=(
            "Hello,\n\nSomeone cannot come, and we need help with this shift: {shift}.\n"
            "It starts at {time} on {day}.\n"
            "The first person who presses this link gets the shift:\n\n{link}\n\n"
            "You cannot come? Then you do not need to do anything.\n\nHavana Home Residence\n"
        ),
    ),
    "ar": Texts(
        shift_subject="نوبتك في انتظارك",
        shift_text=(
            "مرحبًا،\n\nتريد أن تأخذ هذه النوبة: {shift}. ليست لك بعد.\n"
            "اضغط على هذا الرابط خلال ساعة واحدة:\n\n{link}\n\n"
            "احتفظ بالرابط. فهو يفتح نوباتك، فلا تشاركه مع أحد.\n"
            "لم تكن أنت؟ إذن لا داعي لأن تفعل شيئًا.\n\nHavana Home Residence\n"
        ),
        own_subject="نوباتك",
        own_text="مرحبًا،\n\nهذا الرابط يفتح نوباتك:\n\n{link}\n\nلا تشاركه مع أحد.\n",
        cancelled_subject="أُلغيت نوبتك",
        cancelled_text=(
            "مرحبًا،\n\nأُلغيت هذه النوبة: {shift}. لا داعي لأن تأتي.\n"
            "شكرًا على مساعدتك.\n\nHavana Home Residence\n"
        ),
        offer_subject="هل يمكنك مساعدتنا ليلًا؟",
        offer_text=(
            "مرحبًا،\n\nلا يستطيع أحد المتطوعين الحضور، ونحتاج إلى مساعدة في هذه النوبة: {shift}.\n"
            "تبدأ في الساعة {time} يوم {day}.\n"
            "أول من يضغط على هذا الرابط يأخذ النوبة:\n\n{link}\n\n"
            "لا تستطيع الحضور؟ إذن لا داعي لأن تفعل شيئًا.\n\nHavana Home Residence\n"
        ),
    ),
    "fr": Texts(
        shift_subject="Votre service vous attend",
        shift_text=(
            "Bonjour,\n\nVous voulez prendre ce service : {shift}. Il n’est pas encore à vous.\n"
            "Ouvrez ce lien dans l’heure :\n\n{link}\n\n"
            "Gardez ce lien. Il ouvre vos services, alors ne le partagez pas.\n"
            "Ce n’était pas vous ? Alors vous n’avez rien à faire.\n\nHavana Home Residence\n"
        ),
        own_subject="Vos services",
        own_text="Bonjour,\n\nCe lien ouvre vos services :\n\n{link}\n\nNe le partagez pas.\n",
        cancelled_subject="Votre service est annulé",
        cancelled_text=(
            "Bonjour,\n\nCe service est annulé : {shift}. Vous n’avez pas besoin de venir.\n"
            "Merci pour votre aide.\n\nHavana Home Residence\n"
        ),
        offer_subject="Pouvez-vous nous aider cette nuit ?",
        offer_text=(
            "Bonjour,\n\nQuelqu’un ne peut pas venir, et il nous manque une personne "
            "pour ce service : {shift}.\nIl commence à {time} le {day}.\n"
            "La première personne qui ouvre ce lien a le service :\n\n{link}\n\n"
            "Vous ne pouvez pas venir ? Alors vous n’avez rien à faire.\n\nHavana Home Residence\n"
        ),
    ),
}
