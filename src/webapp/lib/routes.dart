/// Routes of the web app and the menu items of each role.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'admin/admin_gui.dart';
import 'admin/region_view.dart';
import 'installer/installer_campaigns_view.dart';
import 'installer/installer_gui.dart';
import 'installer/lot_details_view.dart';
import 'municipality/campaign_creation_form_view.dart';
import 'municipality/enrollment_monitoring_view.dart';
import 'municipality/lot_management_view.dart';
import 'municipality/municipality_dashboard_view.dart';
import 'municipality/municipality_gui.dart';
import 'region/installer_management_view.dart';
import 'region/installer_registration_form_view.dart';
import 'region/municipality_management_view.dart';
import 'region/region_gui.dart';
import 'shell/app_shell.dart';
import 'shell/empty_page.dart';

/// A page of the web app: its path and the title shown in the menu.
class AppRoute {
  /// Creates a route with [path] and [title].
  const AppRoute(this.path, this.title);

  /// Path used by the navigator, e.g. `/municipality/dashboard`.
  final String path;

  /// Title of the page and of its menu item, in Italian.
  final String title;
}

/// Argument of [Routes.lotDetails]: the campaign, and the filter of the
/// list, applied again by "← Torna alle campagne".
typedef LotDetailsArguments = ({InstallerCampaign campaign, String filter});

/// All routes of the web app, grouped by role.
abstract final class Routes {
  /// Municipality: list of its campaigns (`MunicipalityDashboardView`).
  static const municipalityDashboard = AppRoute(
    '/municipality/dashboard',
    'Gestione Campagne',
  );

  /// Municipality: campaign creation form (`CampaignCreationFormView`),
  /// opened by "+Nuova Campagna"; not a menu item (web UI spec, page 3).
  static const newCampaign = AppRoute(
    '/municipality/new-campaign',
    'Nuova campagna',
  );

  /// Municipality: the creation form in edit mode, opened by "Modifica" with
  /// the [CampaignSummary] as the argument (RF_GCO_2): the same path as
  /// [newCampaign], with the title "Modifica campagna" in the top bar.
  static const _editCampaign = AppRoute(
    '/municipality/new-campaign',
    CampaignCreationFormView.editTitle,
  );

  /// Municipality: monitoring of the enrollments (`EnrollmentMonitoringView`,
  /// RF_GCO_4), opened from a campaign of the dashboard.
  static const enrollmentMonitoring = AppRoute(
    '/municipality/enrollments',
    'Monitoraggio Adesioni',
  );

  /// Municipality: lots of a campaign (`LotManagementView`, RF_GCO_6),
  /// opened by "Gestisci lotti" with the [CampaignSummary] as the argument;
  /// not a menu item.
  static const lotManagement = AppRoute('/municipality/lots', 'Gestione Lotti');

  /// Region: the municipalities it registered and the creation of their
  /// accounts (`MunicipalityManagementView`, RF_GR_5).
  static const municipalities = AppRoute(
    '/region/municipalities',
    'Gestione Comuni',
  );

  /// Region: the installers it registered (`InstallerManagementView`,
  /// UC_GR_4).
  static const installers = AppRoute(
    '/region/installers',
    'Gestione Installatori',
  );

  /// Region: installer registration form (`InstallerRegistrationFormView`),
  /// opened by "+ Registra installatore"; not a menu item.
  static const newInstaller = AppRoute(
    '/region/new-installer',
    'Registra installatore',
  );

  /// Installer: open campaigns of its operating area
  /// (`InstallerCampaignsView`, UC_GI_1).
  static const installerCampaigns = AppRoute(
    '/installer/campaigns',
    'Campagne',
  );

  /// Installer: lots of a campaign (`LotDetailsView`, UC_GI_1), opened by
  /// "Visualizza lotti" with the campaign and the filter of the list as the
  /// argument ([LotDetailsArguments]); not a menu item.
  static const lotDetails = AppRoute('/installer/lots', 'Dettaglio lotti');

  /// Admin: the regions and the creation of their accounts (`RegionView`,
  /// RF_GA_1).
  static const region = AppRoute('/admin/region', 'Regione');

  /// Menu items of each role, keyed by the value of [Session.role]: the
  /// names of the `Role` enum in docs/conventions.md (SDD 3.2.2).
  static const Map<String, List<AppRoute>> _byRole = {
    'MUNICIPALITY': [municipalityDashboard, enrollmentMonitoring],
    'REGION': [municipalities, installers],
    'INSTALLER': [installerCampaigns],
    'ADMIN': [region],
  };

  /// Pages that are not menu items, with the menu item highlighted while they
  /// are open.
  static const List<(AppRoute, AppRoute)> _subpages = [
    (newCampaign, municipalityDashboard),
    (lotManagement, municipalityDashboard),
    (newInstaller, installers),
    (lotDetails, installerCampaigns),
  ];

  /// Title of the menu of each role (web UI spec, page 2; UC_GR_4 and
  /// UC_GI_1 mockups).
  static const Map<String, String> _menuTitles = {
    'MUNICIPALITY': 'MENU COMUNE',
    'REGION': 'MENU REGIONE',
    'INSTALLER': 'MENU INSTALLATORE',
  };

  /// Login page, the first page when nobody is logged in (RF_GU_1).
  static const loginPath = '/login';

  /// "Arrivederci!" page, shown after the logout (RF_GU_4).
  static const goodbyePath = '/goodbye';

  /// Message of the 403 of a route of another role (`@role_required`,
  /// docs/conventions.md 4.1), shown once for every page (RNF_AF_2).
  static const forbiddenMessage = 'Operazione non consentita';

  /// Roles that may use the web app; citizens use the Android app.
  static const allowedRoles = {'MUNICIPALITY', 'REGION', 'INSTALLER', 'ADMIN'};

  /// Menu items for [role]; empty when the role has no web app pages.
  static List<AppRoute> forRole(String? role) => _byRole[role] ?? const [];

  /// Title of the menu of [role], or null.
  static String? menuTitleFor(String? role) => _menuTitles[role];

  /// Every page of [role]: its menu items and the pages they open.
  static List<AppRoute> pagesFor(String? role) => [
    ...forRole(role),
    for (final (AppRoute page, AppRoute parent) in _subpages)
      if (forRole(role).contains(parent)) page,
  ];

  /// Every page of every role (RNF_AF_2): the paths the route guard knows.
  static List<AppRoute> _allPages() => [
    for (final role in _byRole.keys) ...pagesFor(role),
  ];

  /// The menu item to highlight while [page] is open: its parent for a page
  /// that is not a menu item.
  static AppRoute? menuItemOf(AppRoute? page) =>
      _subpages.where((pair) => pair.$1 == page).firstOrNull?.$2 ?? page;

  /// Builds the page for [settings].
  ///
  /// "Arrivederci!" for [goodbyePath]; the login page when nobody is logged
  /// in, or when the route is a page of another role (RNF_AF_2: the session
  /// is kept); otherwise the shell showing the requested route, or the role's
  /// first page when the route is no page of the web app.
  ///
  /// The pages of the municipality call the API through [municipalityGui],
  /// those of the region through [regionGui], those of the installer
  /// through [installerGui] and those of the admin through [adminGui].
  static Route<void> onGenerateRoute(
    RouteSettings settings,
    Session session,
    UserGUI userGui,
    MunicipalityGUI municipalityGui,
    RegionGUI regionGui,
    InstallerGUI installerGui,
    AdminGUI adminGui,
  ) {
    if (settings.name == goodbyePath) {
      return MaterialPageRoute<void>(
        settings: settings,
        builder: (context) =>
            GoodbyeView(onLogin: () => _openOnly(context, loginPath)),
      );
    }
    if (!session.isLoggedIn) {
      return _loginRoute(session, userGui);
    }
    final pages = pagesFor(session.role);
    final requested = pages
        .where((item) => item.path == settings.name)
        .firstOrNull;
    // Route guard (RNF_AF_2): a page of another role opens the login page.
    if (requested == null &&
        _allPages().any((item) => item.path == settings.name)) {
      return _loginRoute(session, userGui);
    }
    final current = requested ?? forRole(session.role).firstOrNull;
    // The creation form with a campaign edits it (RF_GCO_2).
    final shown =
        current == newCampaign && settings.arguments is CampaignSummary
        ? _editCampaign
        : current;
    return MaterialPageRoute<void>(
      settings: settings,
      builder: (context) => AppShell(
        session: session,
        current: shown,
        highlighted: menuItemOf(current),
        menuTitle: menuTitleFor(session.role),
        page: current == null
            ? null
            : _page(
                context,
                current,
                settings.arguments,
                userGui,
                municipalityGui,
                regionGui,
                installerGui,
                adminGui,
              ),
        onLogout: () async {
          await userGui.logout();
          if (context.mounted) {
            _openOnly(context, goodbyePath);
          }
        },
      ),
    );
  }

  /// Listener of the errors of the API (`ApiClient.onError`): a 403 of
  /// another role ([forbiddenMessage]) shows "Operazione non consentita" as
  /// an error on the page of [navigatorKey] while [session] is logged in.
  ///
  /// The 403s of the ownership checks have their own message, which the page
  /// shows, and 401s go back to the login page through `onSessionExpired`.
  static void onApiError(
    Session session,
    GlobalKey<NavigatorState> navigatorKey,
    ApiException error,
  ) {
    if (error.code != ApiClient.forbiddenCode ||
        error.message != forbiddenMessage ||
        !session.isLoggedIn) {
      return;
    }
    final context = navigatorKey.currentContext;
    if (context != null && context.mounted) {
      showOutcome(context, forbiddenMessage, isError: true);
    }
  }

  /// The login page; after the login it opens the first page of the role
  /// of [session].
  static Route<void> _loginRoute(Session session, UserGUI userGui) =>
      MaterialPageRoute<void>(
        settings: const RouteSettings(name: loginPath),
        builder: (context) => LoginView(
          allowedRoles: allowedRoles,
          userGui: userGui,
          onLogin: () => _openOnly(
            context,
            forRole(session.role).firstOrNull?.path ?? '/',
          ),
        ),
      );

  /// The page of [route]: a view of its subsystem, or "In arrivo".
  static Widget _page(
    BuildContext context,
    AppRoute route,
    Object? arguments,
    UserGUI userGui,
    MunicipalityGUI municipalityGui,
    RegionGUI regionGui,
    InstallerGUI installerGui,
    AdminGUI adminGui,
  ) {
    void openDashboard([String? confirmation]) => Navigator.of(
      context,
    ).pushReplacementNamed(municipalityDashboard.path, arguments: confirmation);
    void openForm() =>
        Navigator.of(context).pushReplacementNamed(newCampaign.path);
    void openEdit(CampaignSummary campaign) =>
        Navigator.of(context)
            .pushReplacementNamed(newCampaign.path, arguments: campaign);
    void openMonitoring(CampaignSummary campaign) => Navigator.of(context)
        .pushReplacementNamed(enrollmentMonitoring.path, arguments: campaign);
    void openLotManagement(CampaignSummary campaign) =>
        Navigator.of(context)
            .pushReplacementNamed(lotManagement.path, arguments: campaign);
    void openInstallers() =>
        Navigator.of(context).pushReplacementNamed(installers.path);
    void openInstallerForm() =>
        Navigator.of(context).pushReplacementNamed(newInstaller.path);
    void openCampaigns(String filter) =>
        Navigator.of(context)
            .pushReplacementNamed(installerCampaigns.path, arguments: filter);
    void openLots(InstallerCampaign campaign, String filter) =>
        Navigator.of(context).pushReplacementNamed(
          lotDetails.path,
          arguments: (campaign: campaign, filter: filter),
        );
    // A 401: the token expired or was logged out. The session is cleared and
    // the login page opens with the message of the backend.
    Future<void> backToLogin(String message) async {
      await userGui.logout();
      if (!context.mounted) {
        return;
      }
      showOutcome(context, message, isError: true);
      _openOnly(context, loginPath);
    }

    return switch (route.path) {
      '/municipality/dashboard' => MunicipalityDashboardView(
        gui: municipalityGui,
        onNewCampaign: openForm,
        onSessionExpired: backToLogin,
        confirmation: arguments is String ? arguments : null,
        onOpenCampaign: openMonitoring,
        onManageLots: openLotManagement,
        onEditCampaign: openEdit,
      ),
      '/municipality/new-campaign' => CampaignCreationFormView(
        gui: municipalityGui,
        onCreated: openDashboard,
        onCancel: openDashboard,
        onSessionExpired: backToLogin,
        onNewCampaign: openForm,
        campaign: arguments is CampaignSummary ? arguments : null,
      ),
      '/municipality/enrollments' => EnrollmentMonitoringView(
        gui: municipalityGui,
        campaign: arguments is CampaignSummary ? arguments : null,
        onSessionExpired: backToLogin,
      ),
      '/municipality/lots' => LotManagementView(
        gui: municipalityGui,
        campaign: arguments is CampaignSummary ? arguments : null,
        onBack: openDashboard,
        onSessionExpired: backToLogin,
      ),
      '/region/municipalities' => MunicipalityManagementView(
        gui: regionGui,
        onSessionExpired: backToLogin,
      ),
      '/region/installers' => InstallerManagementView(
        gui: regionGui,
        onRegisterInstaller: openInstallerForm,
        onSessionExpired: backToLogin,
      ),
      '/region/new-installer' => InstallerRegistrationFormView(
        gui: regionGui,
        onDone: openInstallers,
        onCancel: openInstallers,
        onSessionExpired: backToLogin,
      ),
      '/installer/campaigns' => InstallerCampaignsView(
        gui: installerGui,
        onOpenCampaign: openLots,
        onSessionExpired: backToLogin,
        initialFilter: arguments is String ? arguments : '',
      ),
      '/installer/lots' => LotDetailsView(
        gui: installerGui,
        campaign: arguments is LotDetailsArguments ? arguments.campaign : null,
        onBack: () => openCampaigns(
          arguments is LotDetailsArguments ? arguments.filter : '',
        ),
        onSessionExpired: backToLogin,
      ),
      '/admin/region' => RegionView(
        gui: adminGui,
        onSessionExpired: backToLogin,
      ),
      _ => const EmptyPage(),
    };
  }

  /// Opens [path] and removes every page below it, so that "back" does not
  /// return to a page of the previous session.
  static void _openOnly(BuildContext context, String path) {
    Navigator.of(context).pushNamedAndRemoveUntil(path, (_) => false);
  }
}
