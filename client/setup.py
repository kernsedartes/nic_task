from setuptools import find_packages, setup

setup(
    name="rabbitmq_client",
    version="1.0.0",
    author="R&EC SPb ETU",
    author_email="info@nicetu.spb.ru",
    url="http://nicetu.spb.ru",
    description="Работа с брокером сообщений, клиентская часть",
    long_description="",
    zip_safe=False,
    packages=find_packages(include=["rabbitmq_client", "rabbitmq_client.*", "proto", "proto.*"]),
)
