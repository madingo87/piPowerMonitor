#!/usr/bin/python3
# Source: https://github.com/librerpi/rpi-tools/blob/master/pi5_voltage.py

from subprocess import getoutput
import re
import time as sleeper
from datetime import datetime, time


time
def collect_data():
  total_watts = 0
  date = datetime.now().strftime("%Y-%d-%mT%H:%M:%S")
  file_name = '/home/martin/projects/power_monitor/data/pi5_watts_'+date+'.csv'
  with open(file_name, 'w') as file:
    # res = run(["vcgencmd","pmic_read_adc","|", "grep","current", "|", "sed" , "" , ""], capture_output=True)
    lines = getoutput('vcgencmd pmic_read_adc | grep current | sed \'s/^[ \t]*//\' | awk \'{print $1}\'')
    lines = lines.split('\n')
    for entry in lines:
      entry = entry.rstrip()
      file.write(entry)
      file.write(',')
    file.write('W_Sum,W_Total\n')

  while (True):
    if datetime.now().time() > time(23,50):
      print("EOD -> closing script")
      break
    with open(file_name, 'a') as file:
      res = getoutput("vcgencmd pmic_read_adc") #run(["vcgencmd","pmic_read_adc"], capture_output=True)
      lines = res.splitlines()
      watts = {}
      for line in lines:
        res = re.search('([A-Z_0-9]+)_[VA] (current|volt)\(([0-9]+)\)=([0-9.]+)', line)
        if res.group(1) in watts:
          watts[res.group(1)][res.group(2)] = res.group(4)
        else:
          watts[res.group(1)] = { res.group(2): res.group(4) } 

      sum_watt = 0
      for w in watts:
        if len(watts[w].keys()) == 2:
          watt = float(watts[w]["current"]) * float(watts[w]["volt"])
          sum_watt += watt
          file.write(str(watt))
          file.write(',')
      file.write(str(sum_watt))
      file.write(',')
      total_watts+=sum_watt
      file.write(str(total_watts))
      file.write('\n')
    sleeper.sleep(60)

collect_data()
