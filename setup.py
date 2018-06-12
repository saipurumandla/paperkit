from setuptools import setup

setup(
    name='paperkit',
    version='1.0.0',
    description='Small tools for pdf files',
    packages=['paperkit', 'paperkit.tools'],
    python_requires='>=3.6',
    package_data={'paperkit': ['templates/*.html', 'static/*']},
    install_requires=['Flask>=0.12.2', 'Pillow>=4.3.0', 'PyPDF2>=1.26.0',
                      'CairoSVG>=2.0.0', 'WeasyPrint>=0.33', 'pycryptodome>=3.4.3',
                      'ocrmypdf>=5.4.2', 'redis>=2.10.6', 'rq>=0.9.1'],
    entry_points={'console_scripts': ['paperkit = paperkit.__main__:main']},
)
