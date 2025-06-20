from django.urls import path, re_path
from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name="home"),
    path('debug/', views.debug_backend, name="debug"),
    path('logout/', LogoutView.as_view(next_page='/'), name='logout'),
    path('services/', views.services, name="services"),

    path('characters/', views.characters_index, name="characters_index"),
    re_path(r'^characters/delete/([0-9]+)$', views.characters_delete, name="characters_delete"),
    re_path(r'^character/([0-9]+)$', views.characters_view, name="characters_view"),

    path('groups/', views.groups_index, name="groups_index"),
    re_path(r'^groups/([0-9]+)/leave$', views.groups_leave, name="groups_leave"),
    re_path(r'^groups/([0-9]+)/join$', views.groups_join, name="groups_join"),
    re_path(r'^groups/([0-9]+)/apply$', views.groups_apply, name="groups_apply"),

    path('toggle_theme/', views.toggle_theme, name="toggle_theme"),

    path('services/forum/update_password/', views.update_forum_password, name="update_forum_password"),

    path('ships/', views.assets_index, name="assets_index"),
    re_path(r'^ship/([0-9]+)$', views.assets_viewship, name="assets_viewship"),

    re_path(r'^admin/users/(?P<page>[0-9]+)/(?P<order_by>[a-zA-Z_]+)?$', views.registeredusers_index, name="registeredusers_index"),
    re_path(r'^admin/user/([0-9]+)$', views.view_user, name="view_user"),
    re_path(r'^admin/user/([0-9]+)/unlinkdiscord$', views.unlink_discord, name="unlink_discord"),
    re_path(r'^admin/user/([0-9]+)/updategroups$', views.user_updategroups, name="user_updategroups"),
    path('admin/user/all/updategroups', views.user_updategroups_all, name="user_updategroups_all"),

    re_path(r'admin/ships/([0-9]+)$', views.adminassets_index, name="adminassets_index"),
    re_path(r'admin/ship/([0-9]+)$', views.adminassets_viewship, name="adminassets_viewship"),

    re_path(r'^admin/characters/(?P<page>[0-9]+)/(?P<order_by>[a-zA-Z_]+)?$', views.characteradmin_index, name="characteradmin_index"),
    re_path(r'^admin/chararacter/([0-9]+)$', views.characteradmin_view, name="characteradmin_view"),

    path('admin/groups/', views.groupadmin_index, name="groupadmin_index"),
    path('admin/groups/create', views.groupadmin_create, name="groupadmin_create"),
    re_path(r'^admin/groups/([0-9]+)/$', views.groupadmin_edit, name="groupadmin_edit"),
    re_path(r'^admin/groups/([0-9]+)/delete$', views.groupadmin_delete, name="groupadmin_delete"),
    re_path(r'^admin/groups/([0-9]+)/kick/([0-9]+)$', views.groupadmin_kick, name="groupadmin_kick"),
    re_path(r'^admin/groups/app/([0-9]+)/([\w]*)$', views.groupadmin_app_complete, name="groupadmin_app_complete"),

    path('admin/corp/audit/', views.corpaudit_search, name="corpaudit_search"),
    re_path(r'^admin/corp/audit/([0-9]+)$', views.corpaudit_view, name="corpaudit_view"),
    re_path(r'^admin/corp/audit/([0-9]+)/([a-z]+)$', views.corpaudit_view, name="corpaudit_view"),

    path('admin/assets/search/', views.assetsearch_index, name="assetsearch_index"),

    path('logistics/structures/', views.structures_index, name="structures_index"),
    re_path(r'^logistics/structures/corp/([0-9]+)/([a-z]*)$', views.structures_list_corp, name="structures_list_corp"),
    re_path(r'^logistics/structures/system/([0-9]+)/([a-z]*)$', views.structures_list_system, name="structures_list_system"),
    re_path(r'^logistics/structures/([0-9]+)/state/([a-z]+)$', views.structures_fuelnotification_toggle, name="structures_fuelnotification_toggle"),

    path('settings/webhooks/', views.settings_webhooks_index, name="settings_webhooks_index")
]
