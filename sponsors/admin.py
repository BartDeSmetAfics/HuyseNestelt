from django.contrib import admin

from .models import (
    Activiteit,
    Bijdrage,
    Contactmoment,
    Contactpersoon,
    EmailLog,
    EmailTemplate,
    Sponsor,
)


class ContactpersoonInline(admin.TabularInline):
    model = Contactpersoon
    extra = 0


@admin.register(Sponsor)
class SponsorAdmin(admin.ModelAdmin):
    list_display = ("naam", "type", "status", "gemeente", "email")
    list_filter = ("status", "type")
    search_fields = ("naam", "email", "gemeente")
    inlines = [ContactpersoonInline]


admin.site.register(Contactmoment)
admin.site.register(Bijdrage)
admin.site.register(Activiteit)
admin.site.register(EmailTemplate)
admin.site.register(EmailLog)
