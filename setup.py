#!/usr/bin/env python3
"""
Unified IPsec Solution - Setup Configuration
"""

from setuptools import setup, find_packages
import os

# Read README for long description
def read_file(filename):
    with open(os.path.join(os.path.dirname(__file__), filename), encoding='utf-8') as f:
        return f.read()

# Read requirements
def read_requirements(filename):
    with open(filename, 'r') as f:
        return [line.strip() for line in f if line.strip() and not line.startswith('#')]

setup(
    name='unified-ipsec-solution',
    version='1.0.0',
    author='Your Organization',
    author_email='security@yourorg.com',
    description='Unified Cross-Platform IPsec Solution for Network Security',
    long_description=read_file('README.md'),
    long_description_content_type='text/markdown',
    url='https://github.com/your-org/unified-ipsec-solution',
    packages=find_packages(exclude=['tests', 'tests.*', 'docs']),
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: System Administrators',
        'License :: OSI Approved :: MIT License',
        'Operating System :: OS Independent',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Topic :: System :: Networking',
        'Topic :: Security :: Cryptography',
    ],
    python_requires='>=3.9',
    install_requires=read_requirements('requirements.txt'),
    extras_require={
        'dev': [
            'pytest>=7.4.3',
            'pytest-cov>=4.1.0',
            'black>=23.12.0',
            'flake8>=6.1.0',
            'mypy>=1.7.1',
        ],
        'windows': ['pywin32>=306'],
        'linux': ['vici>=5.9.0'],
    },
    entry_points={
        'console_scripts': [
            'ipsec-cli=cli.main:main',
            'ipsec-server=central_management.app:run_server',
            'ipsec-agent=agents.common.agent_runner:main',
        ],
    },
    include_package_data=True,
    package_data={
        '': ['*.yaml', '*.yml', '*.json', '*.j2', '*.plist'],
    },
    zip_safe=False,
)
