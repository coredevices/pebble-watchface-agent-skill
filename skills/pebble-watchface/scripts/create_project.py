#!/usr/bin/env python3
"""
Pebble Project Creator (Watchfaces, Watchapps & Plugins — SDK 4.44+ / Manifest v2)

Creates a new Pebble watchface or standalone plugin project with the correct
structure, Manifest Version 2 permissions, and build files.

Usage:
    python create_project.py <project_name> [options]

Options:
    --animated    Use animated watchface template (default)
    --static      Use static/analog watchface template
    --weather     Use weather watchface template (Pebble Plugins weather/location)
    --open-meteo  Use weather watchface template with direct Open-Meteo HTTP
    --plugin      Create a standalone phone-side plugin project (projectType: "plugin")
    --cmake       Generate CMakeLists.txt instead of wscript (pebble-tool 5.2+)
    --author      Author name
    --display     Display name
"""

import argparse
import json
import shutil
import sys
import uuid
from pathlib import Path


def slugify(name):
    """Convert name to a valid npm/Pebble slug"""
    return name.lower().replace(' ', '-').replace('_', '-')


def generate_uuid():
    """Generate a random UUID v4"""
    return str(uuid.uuid4())


def create_package_json(project_path, name, display_name, author, template_type='animated'):
    """Create Manifest v2 package.json"""
    slug = slugify(name)

    if template_type == 'plugin':
        content = {
            "name": slug,
            "author": author,
            "version": "1.0.0",
            "keywords": ["pebble-app"],
            "private": True,
            "pebble": {
                "displayName": display_name,
                "uuid": generate_uuid(),
                "sdkVersion": "3",
                "projectType": "plugin",
                "configPage": "src/config.html",
                "usesPermissions": [],
                "plugin": {
                    "description": f"{display_name} Pebble plugin.",
                    "script": "src/plugin/index.js",
                    "sources": [
                        {
                            "category": "custom",
                            "items": ["status"],
                            "properties": {
                                "name": ["shortText"],
                                "value": ["shortText", "longText", "numericValue"]
                            },
                            "supportsMultiple": False,
                            "callerPermissions": [],
                            "suggestedRefreshIntervalSec": 300
                        }
                    ],
                    "actions": []
                }
            }
        }
    else:
        content = {
            "name": slug,
            "author": author,
            "version": "1.0.0",
            "keywords": ["pebble-app"],
            "private": True,
            "dependencies": {},
            "pebble": {
                "displayName": display_name,
                "uuid": generate_uuid(),
                "sdkVersion": "3",
                "enableMultiJS": True,
                "targetPlatforms": ["emery"],
                "watchapp": {
                    "watchface": True
                },
                "usesPermissions": [],
                "resources": {
                    "media": []
                }
            }
        }

        if template_type == 'weather':
            content["pebble"]["messageKeys"] = ["TEMPERATURE", "CONDITIONS", "REQUEST_WEATHER"]
            content["pebble"]["usesPermissions"] = [
                {
                    "name": "Location",
                    "reason": "To show the weather where you are",
                    "required": True
                }
            ]
        elif template_type == 'open-meteo':
            content["pebble"]["capabilities"] = ["location"]
            content["pebble"]["messageKeys"] = ["TEMPERATURE", "CONDITIONS", "REQUEST_WEATHER"]
            content["pebble"]["usesPermissions"] = [
                {
                    "name": "Location",
                    "reason": "To look up weather where you are",
                    "required": True
                },
                {
                    "name": "Internet",
                    "parameters": {"domains": ["api.open-meteo.com"]},
                    "reason": "To fetch weather from Open-Meteo",
                    "required": True
                }
            ]

    with open(project_path / 'package.json', 'w') as f:
        json.dump(content, f, indent=2)
        f.write('\n')

    print("  Created package.json (Manifest v2)")


def create_build_file(project_path, name, template_type, use_cmake, skill_path):
    """Create wscript or CMakeLists.txt"""
    slug = slugify(name).replace('-', '_')
    if use_cmake:
        tpl_name = 'plugin-CMakeLists.txt.template' if template_type == 'plugin' else 'CMakeLists.txt.template'
        tpl = skill_path / 'templates' / tpl_name
        content = tpl.read_text().replace('{{PROJECT_NAME}}', slug)
        (project_path / 'CMakeLists.txt').write_text(content)
        print(f"  Created CMakeLists.txt from {tpl_name}")
        return

    tpl_name = 'plugin-wscript.template' if template_type == 'plugin' else 'wscript.template'
    tpl = skill_path / 'templates' / tpl_name
    if tpl.exists():
        shutil.copy(tpl, project_path / 'wscript')
        print(f"  Created wscript from {tpl_name}")
    else:
        raise FileNotFoundError(f"Missing template: {tpl}")


def create_gitignore(project_path):
    """Create .gitignore file"""
    content = """# Build artifacts
build/

# IDE files
.vscode/
.idea/
*.swp
*.swo
*~

# OS files
.DS_Store
Thumbs.db

# Pebble SDK
.pebble-sdk/
"""
    (project_path / '.gitignore').write_text(content)
    print("  Created .gitignore")


def copy_template(project_path, template_type, skill_path):
    """Copy starter source files from templates/"""
    if template_type == 'plugin':
        plugin_dir = project_path / 'src' / 'plugin'
        plugin_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy(skill_path / 'templates' / 'plugin-index.js', plugin_dir / 'index.js')
        shutil.copy(skill_path / 'templates' / 'plugin-config.html', project_path / 'src' / 'config.html')
        print("  Created src/plugin/index.js and src/config.html")
        return

    c_templates = {
        'animated': 'animated-watchface.c',
        'static': 'static-watchface.c',
        'weather': 'weather-watchface.c',
        'open-meteo': 'weather-watchface.c',
    }
    template_file = c_templates.get(template_type, 'animated-watchface.c')
    template_path = skill_path / 'templates' / template_file

    c_dir = project_path / 'src' / 'c'
    c_dir.mkdir(parents=True, exist_ok=True)

    if template_path.exists():
        shutil.copy(template_path, c_dir / 'main.c')
        print(f"  Created src/c/main.c from {template_file}")
    else:
        (c_dir / 'main.c').write_text('#include <pebble.h>\n\nint main(void) {\n    app_event_loop();\n    return 0;\n}\n')
        print("  Created src/c/main.c (minimal)")

    if template_type in ('weather', 'open-meteo'):
        pkjs_dir = project_path / 'src' / 'pkjs'
        pkjs_dir.mkdir(parents=True, exist_ok=True)
        pkjs_name = 'pkjs-weather.js' if template_type == 'weather' else 'pkjs-weather-openmeteo.js'
        shutil.copy(skill_path / 'templates' / pkjs_name, pkjs_dir / 'index.js')
        print(f"  Created src/pkjs/index.js from {pkjs_name}")


def main():
    parser = argparse.ArgumentParser(description='Create a new Pebble project (watchface or plugin)')
    parser.add_argument('name', help='Project name')
    parser.add_argument('--animated', action='store_true', help='Use animated watchface template')
    parser.add_argument('--static', action='store_true', help='Use static/analog watchface template')
    parser.add_argument('--weather', action='store_true', help='Use weather watchface template (Pebble Plugins)')
    parser.add_argument('--open-meteo', dest='open_meteo', action='store_true',
                        help='Use weather watchface template with direct Open-Meteo HTTP')
    parser.add_argument('--plugin', action='store_true', help='Create standalone phone-side plugin project')
    parser.add_argument('--cmake', action='store_true', help='Generate CMakeLists.txt instead of wscript')
    parser.add_argument('--author', default='Your Name', help='Author name')
    parser.add_argument('--display', default=None, help='Display name')
    parser.add_argument('--output', '-o', default='.', help='Output directory')

    args = parser.parse_args()

    if args.plugin:
        template_type = 'plugin'
    elif args.static:
        template_type = 'static'
    elif args.open_meteo:
        template_type = 'open-meteo'
    elif args.weather:
        template_type = 'weather'
    else:
        template_type = 'animated'

    display_name = args.display or args.name
    output_path = Path(args.output).resolve()
    project_path = output_path / slugify(args.name)

    if project_path.exists():
        print(f"Error: Directory already exists: {project_path}")
        sys.exit(1)

    print(f"\nCreating Pebble project: {args.name}")
    print(f"Template: {template_type}")
    print(f"Location: {project_path}\n")

    project_path.mkdir(parents=True)
    if template_type != 'plugin':
        (project_path / 'resources' / 'fonts').mkdir(parents=True)
        (project_path / 'resources' / 'images').mkdir(parents=True)

    skill_path = Path(__file__).resolve().parent.parent

    create_package_json(project_path, args.name, display_name, args.author, template_type)
    create_build_file(project_path, args.name, template_type, args.cmake, skill_path)
    create_gitignore(project_path)
    copy_template(project_path, template_type, skill_path)

    print("\n✓ Project created successfully!")
    print("\nNext steps:")
    print(f"  1. cd {project_path}")
    print("  2. pebble build")
    if template_type == 'plugin':
        print("  3. pebble install --emulator emery && pebble plugins")
        print("  4. pebble emu-app-config   # open bundled configPage")
    else:
        print("  3. pebble install --emulator emery")
        print("  4. pebble screenshot --no-open --emulator emery screenshot_emery.png")


if __name__ == '__main__':
    main()
