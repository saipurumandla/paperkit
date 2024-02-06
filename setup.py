from setuptools import setup

setup(
    name='paperkit',
    version='1.0.0',
    description='Small tools for pdf files',
    packages=['paperkit', 'paperkit.routers', 'paperkit.tools',
              'paperkit.workflows'],
    python_requires='>=3.11',
    package_data={'paperkit': ['templates/*.html', 'static/*', 'static/feather/*',
                               'static/fflate/*', 'static/js/*', 'static/pdf-lib/*',
                               'static/pdfjs/*']},
    install_requires=['Jinja2>=3.1.2', 'Pillow>=10.0.0', 'PyMuPDF>=1.22.5,<1.23',
                      'aiofiles>=23.2.1', 'asn1crypto>=1.5.1', 'cryptography>=41.0.3',
                      'fastapi>=0.103.1', 'numpy>=1.25.2', 'ocrmypdf>=14.4.0',
                      'opencv-python-headless>=4.8.0', 'openpyxl>=3.1.2', 'pdf2docx>=0.5.8', 'pdfplumber>=0.10.3', 'pikepdf>=8.4.0', 'pydantic>=2.3.0',
                      'pyHanko>=0.20.0', 'pypdf>=3.15.4', 'python-multipart>=0.0.6',
                      'redis>=5.0.0', 'reportlab>=4.0.4', 'rq>=1.15.1', 'uvicorn>=0.23.2',
                      'weasyprint>=59.0'],
    entry_points={'console_scripts': ['paperkit = paperkit.__main__:main']},
)
