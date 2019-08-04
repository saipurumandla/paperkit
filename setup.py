from setuptools import setup

setup(
    name='paperkit',
    version='1.0.0',
    description='Small tools for pdf files',
    packages=['paperkit', 'paperkit.tools'],
    python_requires='>=3.7',
    package_data={'paperkit': ['templates/*.html', 'static/*', 'static/pdfjs/*']},
    install_requires=['Flask>=1.0.2', 'Pillow>=5.4.1', 'pikepdf>=1.5.0', 'PyPDF2>=1.26.0',
                      'CairoSVG>=2.0.0', 'WeasyPrint>=0.33', 'pycryptodome>=3.7.3',
                      'ocrmypdf>=6.2.5', 'redis>=3.1.0', 'reportlab>=3.5.13',
                      'rq>=0.13.0'],
    entry_points={'console_scripts': ['paperkit = paperkit.__main__:main']},
)
