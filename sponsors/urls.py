from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.dashboard, name="dashboard"),
    # sponsors
    path("sponsors/", v.SponsorList.as_view(), name="sponsor_list"),
    path("sponsors/nieuw/", v.SponsorCreate.as_view(), name="sponsor_new"),
    path("sponsors/<int:pk>/", v.SponsorDetail.as_view(), name="sponsor_detail"),
    path("sponsors/<int:pk>/bewerken/", v.SponsorUpdate.as_view(), name="sponsor_edit"),
    path("sponsors/<int:pk>/verwijderen/", v.SponsorDelete.as_view(), name="sponsor_delete"),
    # onderdelen van een sponsor
    path("sponsors/<int:sponsor_pk>/contactpersoon/nieuw/", v.cp_create, name="cp_new"),
    path("sponsors/<int:sponsor_pk>/contactpersoon/<int:pk>/", v.cp_update, name="cp_edit"),
    path("sponsors/<int:sponsor_pk>/contactpersoon/<int:pk>/verwijderen/", v.cp_delete, name="cp_delete"),
    path("sponsors/<int:sponsor_pk>/contactmoment/nieuw/", v.cm_create, name="cm_new"),
    path("sponsors/<int:sponsor_pk>/contactmoment/<int:pk>/", v.cm_update, name="cm_edit"),
    path("sponsors/<int:sponsor_pk>/contactmoment/<int:pk>/verwijderen/", v.cm_delete, name="cm_delete"),
    path("sponsors/<int:sponsor_pk>/bijdrage/nieuw/", v.bj_create, name="bj_new"),
    path("sponsors/<int:sponsor_pk>/bijdrage/<int:pk>/", v.bj_update, name="bj_edit"),
    path("sponsors/<int:sponsor_pk>/bijdrage/<int:pk>/verwijderen/", v.bj_delete, name="bj_delete"),
    # activiteiten en agenda
    path("activiteiten/", v.ActiviteitList.as_view(), name="activiteit_list"),
    path("activiteiten/nieuw/", v.ActiviteitCreate.as_view(), name="activiteit_new"),
    path("activiteiten/<int:pk>/", v.ActiviteitUpdate.as_view(), name="activiteit_edit"),
    path("activiteiten/<int:pk>/verwijderen/", v.ActiviteitDelete.as_view(), name="activiteit_delete"),
    path("agenda/", v.agenda, name="agenda"),
    path("agenda/<int:jaar>/<int:maand>/", v.agenda, name="agenda_maand"),
    path("agenda.ics", v.agenda_ics, name="agenda_ics"),
    # e-mail
    path("email/nieuw/", v.email_nieuw, name="email_nieuw"),
    path("email/verzonden/", v.EmailLogList.as_view(), name="email_log"),
    path("email/sjablonen/", v.TemplateList.as_view(), name="template_list"),
    path("email/sjablonen/nieuw/", v.TemplateCreate.as_view(), name="template_new"),
    path("email/sjablonen/<int:pk>/", v.TemplateUpdate.as_view(), name="template_edit"),
    path("email/sjablonen/<int:pk>/verwijderen/", v.TemplateDelete.as_view(), name="template_delete"),
    # export
    path("export/sponsors.csv", v.export_sponsors, name="export_sponsors"),
    path("export/bijdragen.csv", v.export_bijdragen, name="export_bijdragen"),
    path("export/contactmomenten.csv", v.export_contactmomenten, name="export_contactmomenten"),
]
