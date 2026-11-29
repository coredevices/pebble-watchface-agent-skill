#!/usr/bin/env python3
"""
Pebble Project Validator (C, Alloy, and Plugins — SDK 4.44+ / pebble-tool 5.3+)

Validates project structure, Manifest Version 2 permissions, plugin blocks,
bundled configPage paths, build files (wscript or CMakeLists.txt), and source code.

Usage:
    python validate_project.py /path/to/project

Exit codes:
    0 - All validations passed
    1 - Validation errors found
"""

import json
import re
import sys
from pathlib import Path


class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


VALID_PLATFORMS = {'aplite', 'basalt', 'chalk', 'diorite', 'emery', 'flint', 'gabbro'}
VALID_CAPABILITY_TAGS = VALID_PLATFORMS | {'color', 'bw', 'rect', 'round', 'mic', 'touch', 'speaker'}
VALID_SHAPES = {
    'shortText', 'longText', 'numericValue', 'timestamp', 'boolean', 'icon', 'image',
    'series.shortText', 'series.longText', 'series.numericValue', 'series.timestamp',
    'series.boolean', 'series.icon', 'series.image',
}


def print_status(status, message):
    if status == 'ok':
        print(f"  {Colors.GREEN}✓{Colors.RESET} {message}")
    elif status == 'error':
        print(f"  {Colors.RED}✗{Colors.RESET} {message}")
    elif status == 'warning':
        print(f"  {Colors.YELLOW}!{Colors.RESET} {message}")
    elif status == 'info':
        print(f"  {Colors.BLUE}ℹ{Colors.RESET} {message}")


def is_valid_platform_selector(selector):
    if not isinstance(selector, str) or not selector:
        return False
    parts = selector.split('~')
    return all(part in VALID_CAPABILITY_TAGS for part in parts)


def permission_names(pebble):
    names = set()
    for entry in pebble.get('usesPermissions', []):
        if isinstance(entry, str):
            names.add(entry)
        elif isinstance(entry, dict) and entry.get('name'):
            names.add(entry['name'])
    return names


def validate_package_json(project_path):
    """Validate package.json for C, Alloy, and Plugin projects (Manifest v2)."""
    package_path = project_path / 'package.json'
    errors = []

    if not package_path.exists():
        return ['package.json not found'], {}

    try:
        pkg = json.loads(package_path.read_text())
    except json.JSONDecodeError as e:
        return [f'package.json has invalid JSON: {e}'], {}

    for field in ('name', 'pebble'):
        if field not in pkg:
            errors.append(f'Missing required field: {field}')

    pebble = pkg.get('pebble', {})
    if not isinstance(pebble, dict):
        errors.append('pebble must be an object')
        return errors, {}

    project_type = pebble.get('projectType', 'native')
    is_plugin_only = project_type == 'plugin'
    is_alloy = project_type == 'moddable'

    if 'uuid' not in pebble:
        errors.append('Missing pebble.uuid')
    elif not re.match(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
                      pebble.get('uuid', ''), re.IGNORECASE):
        errors.append('Invalid UUID format')

    if 'displayName' not in pebble:
        errors.append('Missing pebble.displayName')

    if 'sdkVersion' not in pebble:
        print_status('warning', 'pebble.sdkVersion not specified (recommended: "3")')

    # Manifest Version 2 rules (SDK 4.44+)
    if pebble.get('manifestVersion') == 1:
        conflicts = [k for k in ('plugin', 'usesPermissions', 'configPage') if k in pebble]
        if conflicts:
            errors.append(
                f'manifestVersion 1 cannot be combined with {", ".join(conflicts)} (remove manifestVersion to use v2)'
            )
        else:
            print_status('warning', 'manifestVersion 1 is deprecated — run `pebble convert-manifest`')

    if is_plugin_only:
        if 'plugin' not in pebble:
            errors.append('projectType "plugin" requires a pebble.plugin block')
    else:
        if 'watchapp' not in pebble:
            errors.append('Missing pebble.watchapp configuration')
        platforms = pebble.get('targetPlatforms', [])
        for p in platforms:
            if not is_valid_platform_selector(p):
                errors.append(f'Invalid targetPlatforms entry: {p}')
        if is_alloy:
            invalid_alloy = [p for p in platforms if p not in ('emery', 'gabbro')]
            if invalid_alloy:
                errors.append(f'Alloy only supports emery and gabbro (found: {", ".join(invalid_alloy)})')
        elif not platforms:
            print_status('warning', 'No targetPlatforms specified (will build for all)')

    # Validate configPage if local file
    config_page = pebble.get('configPage')
    if config_page and not re.match(r'^https?://', config_page):
        if not (project_path / config_page).is_file():
            errors.append(f'configPage file not found: {config_page}')
        else:
            print_status('ok', f'Bundled configPage exists: {config_page}')

    # Validate plugin block if present
    plugin = pebble.get('plugin')
    if plugin is not None:
        if not isinstance(plugin, dict):
            errors.append('pebble.plugin must be an object')
        else:
            script = plugin.get('script')
            if not script:
                errors.append('pebble.plugin.script is required')
            elif not (project_path / script).is_file():
                errors.append(f'Plugin script not found: {script}')
            else:
                print_status('ok', f'Plugin script exists: {script}')

            for src in plugin.get('sources', []):
                for prop, shapes in (src.get('properties') or {}).items():
                    bad = [s for s in shapes if s not in VALID_SHAPES]
                    if bad:
                        errors.append(f'Invalid shape(s) for {src.get("category")}/{prop}: {", ".join(bad)}')

    # Validate usesPermissions entries
    for entry in pebble.get('usesPermissions', []):
        if isinstance(entry, dict):
            if not entry.get('name'):
                errors.append('usesPermissions object missing "name"')
            if 'reason' not in entry:
                print_status('info', f'Permission "{entry.get("name")}" has no user-facing "reason"')

    if errors:
        for err in errors:
            print_status('error', f'package.json: {err}')
    else:
        print_status('ok', f'package.json is valid (type: {project_type})')

    return errors, pebble


def validate_build_file(project_path):
    has_wscript = (project_path / 'wscript').is_file()
    has_cmake = (project_path / 'CMakeLists.txt').is_file()
    if has_cmake:
        print_status('ok', 'CMakeLists.txt exists (pebble-tool 5.2+)')
    if has_wscript:
        print_status('ok', 'wscript exists')
    if not has_wscript and not has_cmake:
        print_status('error', 'Neither wscript nor CMakeLists.txt found')
        return ['Missing build file (wscript or CMakeLists.txt)']
    return []


def validate_sources(project_path, pebble):
    errors = []
    project_type = pebble.get('projectType', 'native')
    perms = permission_names(pebble)

    if project_type == 'plugin':
        return errors

    src_path = project_path / 'src'
    if not src_path.exists():
        errors.append('src/ directory not found')
        return errors

    if project_type == 'moddable':
        for rel in ('src/c/mdbl.c', 'src/embeddedjs/main.js', 'src/embeddedjs/manifest.json'):
            if (project_path / rel).is_file():
                print_status('ok', f'{rel} exists')
            else:
                errors.append(f'Alloy project missing {rel}')
        js_files = list((project_path / 'src' / 'embeddedjs').rglob('*.js')) if (project_path / 'src' / 'embeddedjs').exists() else []
        for jf in js_files:
            content = jf.read_text(errors='ignore')
            if 'pebble/health' in content and 'Health' not in perms:
                print_status('warning', f'{jf.name}: uses pebble/health without "Health" in usesPermissions')
    else:
        c_sources = list(src_path.rglob('*.c')) + list(src_path.rglob('*.cpp'))
        if not c_sources:
            errors.append('No C/C++ source files found under src/')
        else:
            print_status('ok', f'Found {len(c_sources)} C/C++ source file(s)')
            for sf in c_sources:
                content = sf.read_text(errors='ignore')
                if '#include <pebble.h>' not in content and sf.name == 'main.c':
                    print_status('warning', f'{sf.name}: Missing #include <pebble.h>')
                if 'float ' in content or 'double ' in content:
                    print_status('warning', f'{sf.name}: Uses floating point (fixed-point preferred)')
                if 'window_create' in content and 'window_destroy' not in content:
                    print_status('warning', f'{sf.name}: window_create without window_destroy')
                if 'gpath_create' in content and 'gpath_destroy' not in content:
                    print_status('warning', f'{sf.name}: gpath_create without gpath_destroy')
                if ('mic_capture_start' in content or 'mic_stream_to_phone_start' in content) and 'WatchMicrophone' not in perms:
                    print_status('warning', f'{sf.name}: starts microphone without "WatchMicrophone" in usesPermissions')
                if 'health_service_' in content and 'Health' not in perms:
                    print_status('warning', f'{sf.name}: uses HealthService without "Health" in usesPermissions')

    pkjs_dir = src_path / 'pkjs'
    if pkjs_dir.exists() and list(pkjs_dir.rglob('*.js')):
        print_status('ok', 'src/pkjs/ JavaScript found')
        if 'usesPermissions' not in pebble:
            print_status('warning', 'src/pkjs exists but usesPermissions is not declared (Manifest v2 warns on build)')

    return errors


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} /path/to/pebble/project")
        sys.exit(1)

    project_path = Path(sys.argv[1]).resolve()
    print(f"\n{Colors.BOLD}Validating Pebble Project{Colors.RESET}")
    print(f"Project: {project_path}\n")

    if not project_path.is_dir():
        print_status('error', f'Not a valid directory: {project_path}')
        sys.exit(1)

    all_errors = []

    print(f"{Colors.BOLD}Checking build files...{Colors.RESET}")
    all_errors.extend(validate_build_file(project_path))

    print(f"\n{Colors.BOLD}Validating package.json...{Colors.RESET}")
    pkg_errors, pebble = validate_package_json(project_path)
    all_errors.extend(pkg_errors)

    print(f"\n{Colors.BOLD}Checking sources & permissions...{Colors.RESET}")
    all_errors.extend(validate_sources(project_path, pebble))

    print(f"\n{Colors.BOLD}Summary{Colors.RESET}")
    if all_errors:
        print(f"{Colors.RED}Found {len(all_errors)} error(s){Colors.RESET}")
        for error in all_errors:
            print(f"  • {error}")
        sys.exit(1)

    print(f"{Colors.GREEN}All validations passed!{Colors.RESET}")
    sys.exit(0)


if __name__ == '__main__':
    main()
