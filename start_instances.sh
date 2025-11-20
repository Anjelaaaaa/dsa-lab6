#!/bin/bash

# Запускаем 3 инстанса на разных портах
python app.py 5001 &
python app.py 5002 &
python app.py 5003 &