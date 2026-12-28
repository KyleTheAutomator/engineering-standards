#!/usr/bin/env bash
# Disposable offline Ubuntu amd64 container only. Mount both verified inputs read-only.
# Run bash as PID 1 with the candidate directory and the previous pilot .deb.
set -Eeuo pipefail
export LC_ALL=C
trap 'echo "Runtime verification failed at line $LINENO" >&2' ERR
[[ $# == 2 && $EUID == 0 && $$ == 1 && -d $1 && -f $2 ]]
awk 'NR > 2 && $1 != "lo:" {exit 1} END {if (NR != 3) exit 1}' /proc/net/dev
grep -Fx 'ID=ubuntu' /etc/os-release
grep -Ex 'VERSION_ID="(22|24|26)\.04"' /etc/os-release
[[ $(dpkg --print-architecture) == amd64 && -x /usr/bin/timeout ]]
[[ ! -e /usr/bin/standards && ! -e /usr/share/doc/standards ]]
[[ ! -e /root/user-data && ! -L /root/user-data ]]

candidate=$(realpath "$1")
previous=$(realpath "$2")
current=$candidate/standards_0.1.1_amd64.deb
archive=$candidate/standards-0.1.1-linux-amd64.tar.gz
work=$(mktemp -d)
cd "$candidate"
sha256sum LICENSE THIRD_PARTY_NOTICES sbom.cdx.json standards-0.1.1-linux-amd64.tar.gz \
    standards_0.1.1_amd64.deb | cmp - SHA256SUMS
cd "$work"

# Reject links, extra members, ambiguous names and unexpected ownership before extraction.
inventory() {
    tar --numeric-owner --quoting-style=escape -tvf - | awk 'NF != 6 || $2 != "0/0" {exit 1} {print $1, $6}'
}

# Accept only script-free packages with the expected paths and modes.
inspect_package() {
    [[ $(dpkg-deb -f "$1" Package) == standards ]]
    [[ $(dpkg-deb -f "$1" Version) == "$2" ]]
    [[ $(dpkg-deb -f "$1" Architecture) == amd64 ]]
    dpkg-deb --ctrl-tarfile "$1" | inventory > control
    cmp control - << 'CONTROL'
drwxr-xr-x ./
-rw-r--r-- ./control
CONTROL
    dpkg-deb --fsys-tarfile "$1" | inventory > payload
    cmp payload - << 'PAYLOAD'
drwxr-xr-x ./
drwxr-xr-x ./usr/
drwxr-xr-x ./usr/bin/
-rwxr-xr-x ./usr/bin/standards
drwxr-xr-x ./usr/share/
drwxr-xr-x ./usr/share/doc/
drwxr-xr-x ./usr/share/doc/standards/
-rw-r--r-- ./usr/share/doc/standards/THIRD_PARTY_NOTICES
-rw-r--r-- ./usr/share/doc/standards/copyright
PAYLOAD
}

inspect_package "$previous" 0.1.0
inspect_package "$current" 0.1.1
gzip -dc "$archive" | inventory > members
cmp members - << 'MEMBERS'
-rwxr-xr-x standards
-rw-r--r-- LICENSE
-rw-r--r-- THIRD_PARTY_NOTICES
MEMBERS
mkdir unpacked project
tar -xzf "$archive" -C unpacked
cmp "$candidate/LICENSE" unpacked/LICENSE
cmp "$candidate/THIRD_PARTY_NOTICES" unpacked/THIRD_PARTY_NOTICES
{
    cat "$candidate/LICENSE"
    printf '\nThird-party notices\n\n'
    cat "$candidate/THIRD_PARTY_NOTICES"
} > copyright

cd project
printf 'preserve\n' > README.md
printf 'user data\n' > /root/user-data
sha256sum README.md /root/user-data > "$work/adjacent"

# Check the user's project and unrelated files after every transition.
check_data() {
    sha256sum --check "$work/adjacent"
    [[ ! -e standards.toml ]]
}

# Exercise successful and rejected commands with bounded execution and clean stderr.
smoke() {
    local binary=$1 rc=0
    timeout 10 "$binary" --help > "$work/help" 2> "$work/errors"
    grep -q '^standards <init|' "$work/help"
    timeout 10 "$binary" explain TEST-002 2>> "$work/errors" | grep '^TEST-002 '
    timeout 10 "$binary" --version --json 2>> "$work/errors" | grep -Fx '{"message":"standards 0.1.1","ok":true}'
    timeout 10 "$binary" explain UNKNOWN --json > "$work/rejection" 2>> "$work/errors" || rc=$?
    [[ $rc == 1 && ! -s $work/errors ]]
    grep -Fx '{"message":"Unknown requirement","ok":false}' "$work/rejection"
    check_data
}

# Check the installed package, including the combined license retained by minimal Ubuntu.
docs=/usr/share/doc/standards
install_package() {
    dpkg --install "$1" < /dev/null
    [[ $(dpkg-query -W -f='${Status} ${Version}' standards) == "install ok installed $2" ]]
    dpkg --audit > "$work/issues"
    [[ ! -s $work/issues ]]
    [[ $(stat -c '%a %u %g' /usr/bin/standards) == '755 0 0' ]]
    [[ $(stat -c '%a %u %g' "$docs/copyright") == '644 0 0' ]]
    timeout 10 /usr/bin/standards version 2> "$work/errors" | grep -Fx "standards $2"
    [[ ! -s $work/errors ]]
    if [[ $2 == 0.1.1 ]]; then
        cmp "$work/unpacked/standards" /usr/bin/standards
        cmp "$work/copyright" "$docs/copyright"
        if [[ -e $docs/THIRD_PARTY_NOTICES ]]; then
            cmp "$candidate/THIRD_PARTY_NOTICES" "$docs/THIRD_PARTY_NOTICES"
        fi
        smoke /usr/bin/standards
    fi
    check_data
}

# Confirm both binary and documentation disappear without touching adjacent data.
remove_package() {
    dpkg --remove standards < /dev/null
    local file
    for file in /usr/bin/standards "$docs"/{copyright,THIRD_PARTY_NOTICES}; do
        [[ ! -e $file && ! -L $file ]]
    done
    check_data
}

smoke "$work/unpacked/standards"
install_package "$previous" 0.1.0
sha256sum /usr/bin/standards "$docs/copyright" > "$work/baseline"
install_package "$current" 0.1.1
install_package "$previous" 0.1.0
sha256sum --check "$work/baseline"
remove_package
install_package "$current" 0.1.1
remove_package
