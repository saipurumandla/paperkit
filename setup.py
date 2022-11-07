from setuptools import setup

setup(
    name='paperkit',
    version='1.0.0',
    description='Small tools for pdf files',
    packages=['paperkit', 'paperkit.routers', 'paperkit.tools'],
    python_requires='>=3.9',
    package_data={'paperkit': ['templates/*.html', 'static/*', 'static/feather/*',
                               'static/fflate/*', 'static/js/*', 'static/pdf-lib/*',
                               'static/pdfjs/*']},
    install_requires=['Jinja2>=3.0.1', 'Pillow>=8.3.2', 'PyMuPDF>=1.19.3', 'PyPDF2>=1.26.0',
                      'aiofiles>=0.7.0', 'asn1crypto>=1.5.1', 'cryptography>=38.0.3',
                      'fastapi>=0.68.1', 'numpy>=1.21.2', 'ocrmypdf>=12.4.0',
                      'opencv-python-headless>=4.5.3', 'pikepdf>=2.16.1',
                      'pycryptodome>=3.10.1', 'pyHanko>=0.15.1', 'python-multipart>=0.0.5',
                      'redis>=3.5.3', 'reportlab>=3.6.1', 'rq>=1.9.0', 'uvicorn>=0.15.0',
                      'weasyprint>=53.2'],
    entry_points={'console_scripts': ['paperkit = paperkit.__main__:main']},
)
