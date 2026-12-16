from django.urls import path

from . import views

app_name = "hicsum"

urlpatterns = [
    path("", views.home, name="home"),
    path("c/", views.student_checkin, name="checkin"),
    path("me/", views.my_attendance, name="my_attendance"),
    path("sections/<int:pk>/", views.section_detail, name="section"),
    path("sections/<int:pk>/settings/", views.section_settings, name="section_settings"),
    path("sections/<int:pk>/meetings/from-schedule/", views.create_meetings, name="create_meetings"),
    path("sections/<int:pk>/meetings/add/", views.add_meeting, name="add_meeting"),
    path("sections/<int:pk>/today/", views.take_today, name="take_today"),
    path("sections/<int:pk>/roster/", views.roster, name="roster"),
    path("sections/<int:pk>/roster/upload/", views.roster_upload, name="roster_upload"),
    path("sections/<int:pk>/roster/confirm/", views.roster_confirm, name="roster_confirm"),
    path("sections/<int:pk>/report/", views.report, name="report"),
    path("sections/<int:pk>/export/full.csv", views.export_full, name="export_full"),
    path("sections/<int:pk>/export/grades/", views.export_grades, name="export_grades"),
    path("meetings/<int:pk>/", views.meeting_grid, name="meeting"),
    path("meetings/<int:pk>/mark/", views.mark_update, name="mark_update"),
    path("meetings/<int:pk>/marks.json", views.meeting_marks, name="meeting_marks"),
    path("meetings/<int:pk>/confirm/", views.confirm_checkins, name="confirm_checkins"),
    path("meetings/<int:pk>/checkin/start/", views.checkin_start, name="checkin_start"),
    path("meetings/<int:pk>/checkin/stop/", views.checkin_stop, name="checkin_stop"),
    path("meetings/<int:pk>/projector/", views.projector, name="projector"),
    path("meetings/<int:pk>/projector/state.json", views.projector_state, name="projector_state"),
    path("meetings/<int:pk>/projector/qr.svg", views.projector_qr, name="projector_qr"),
    path("manage/last-attended/", views.last_attended, name="last_attended"),
    path("manage/site-check/", views.site_check, name="site_check"),
]
