
%global debug_package %{nil}
Name:           orbylis-wallpapers
Version:        27.0
Release:        %autorelease -b 5
Summary:        Wallpapers of Orbylis Desktop
# Photographs under their authors' licenses, see LICENSE.md; the drawn Tokyo pair is GPL-3.0-or-later
License:        CC-BY-SA-4.0 AND CC-BY-2.0 AND CC0-1.0 AND GPL-3.0-or-later AND LicenseRef-Fedora-Public-Domain AND LicenseRef-Unsplash AND LicenseRef-Pexels
URL:            https://github.com/orbylis/orbylis-wallpapers
# This spec lives in the source repository; the archive is "git archive" of the released commit
Source0:        %{name}-%{version}.tar.gz

BuildRequires:  meson
BuildRequires:  gcc
BuildRequires:  vala
BuildRequires:  gettext
BuildRequires:  desktop-file-utils
BuildRequires:  libappstream-glib
BuildRequires:  sassc
BuildRequires:  git
BuildRequires:  librsvg2-tools

%description
The wallpapers to choose from in Orbylis Desktop, among them a day and a night
picture for each theme.

It originated at elementary OS (https://github.com/elementary/wallpapers) and
is now maintained by Orbylis Desktop.

%prep
%autosetup

%build
%meson 
%meson_build

%install
%meson_install

# No %%check: the repository holds pictures and has no tests

%files
%license LICENSE.md
"%{_datadir}/backgrounds/A Large Body of Water Surrounded By Mountains.jpg"
"%{_datadir}/backgrounds/A Trail of Footprints In The Sand.jpg"
"%{_datadir}/backgrounds/Ashim DSilva.jpg"
"%{_datadir}/backgrounds/Canazei Granite Ridges.jpg"
"%{_datadir}/backgrounds/Martin Adams.jpg"
"%{_datadir}/backgrounds/Morskie Oko.jpg"
"%{_datadir}/backgrounds/Mr. Lee.jpg"
"%{_datadir}/backgrounds/Nattu Adnan.jpg"
"%{_datadir}/backgrounds/Photo by SpaceX.jpg"
"%{_datadir}/backgrounds/Photo of Valley.jpg"
"%{_datadir}/backgrounds/Snow-Capped Mountain.jpg"
"%{_datadir}/backgrounds/Sunset by the Pier.jpg"
"%{_datadir}/backgrounds/Tj Holowaychuk.jpg"
"%{_datadir}/backgrounds/Viktor Forgacs.jpg"
%{_datadir}/backgrounds/orbylis-stained-glass-day.jpg
%{_datadir}/backgrounds/orbylis-stained-glass-night.jpg
%{_datadir}/backgrounds/orbylis-tokyo-day.jpg
%{_datadir}/backgrounds/orbylis-tokyo-night.jpg
%{_datadir}/backgrounds/orbylis-watson-day.jpg
%{_datadir}/backgrounds/orbylis-watson-night.jpg
%{_datadir}/backgrounds/odin-dark.jpg
%{_datadir}/backgrounds/odin.jpg
%{_metainfodir}/org.orbylis.wallpapers.metainfo.xml

%changelog
%autochangelog
