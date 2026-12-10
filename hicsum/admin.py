from django.contrib import admin

from .models import AbsenceAlert, AuditEvent, Enrollment, Mark, Meeting, Section, SectionStaff, Student, Term


@admin.register(Term)
class TermAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "start_date", "end_date"]
    search_fields = ["name", "code"]


class StaffInline(admin.TabularInline):
    model = SectionStaff
    extra = 1
    autocomplete_fields = ["user"]


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ["label", "title", "external_id", "term", "meeting_days", "checkin_enabled"]
    list_filter = ["term", "checkin_enabled"]
    search_fields = ["external_id", "subject", "course_number", "title", "staff__user__username"]
    inlines = [StaffInline]


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["display_name", "campus_id", "email", "advisor_email", "user"]
    search_fields = ["campus_id", "first_name", "last_name", "email"]
    raw_id_fields = ["user"]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["student", "section", "status", "dropped_on", "extended_checkin"]
    list_filter = ["status", "section__term"]
    search_fields = ["student__campus_id", "student__last_name", "section__external_id"]
    raw_id_fields = ["student", "section"]


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ["section", "date", "taken", "cancelled"]
    list_filter = ["taken", "cancelled", "section__term"]
    search_fields = ["section__external_id", "section__subject", "section__course_number"]
    raw_id_fields = ["section"]
    exclude = ["checkin_secret"]


@admin.register(Mark)
class MarkAdmin(admin.ModelAdmin):
    list_display = ["enrollment", "meeting", "status", "source", "confirmed", "location_ok", "updated_at", "updated_by"]
    list_filter = ["status", "source", "confirmed"]
    raw_id_fields = ["meeting", "enrollment", "updated_by"]


@admin.register(AbsenceAlert)
class AbsenceAlertAdmin(admin.ModelAdmin):
    list_display = ["enrollment", "absences", "sent_at", "to_student", "to_advisor"]
    raw_id_fields = ["enrollment"]
    date_hierarchy = "sent_at"


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ["when", "actor_name", "action", "section_label"]
    list_filter = ["action"]
    search_fields = ["actor_name", "action", "section_label"]
    date_hierarchy = "when"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
