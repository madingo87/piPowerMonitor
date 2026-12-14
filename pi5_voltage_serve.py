#!/usr/bin/python3
# Source: https://github.com/librerpi/rpi-tools/blob/master/pi5_voltage.py

from http.server import BaseHTTPRequestHandler, HTTPServer
from subprocess import run
import re


class DictionaryHandler(BaseHTTPRequestHandler):
  def get_HTML(self, data, total):
      html_content = """
      <!DOCTYPE html>
      <html>
      <head>
          <title>Dictionary Table</title>
          <style>
              table {
                  border-collapse: collapse;
                  width: 50%;
                  margin: 20px auto;
              }
              th, td {
                  border: 1px solid black;
                  padding: 8px;
                  text-align: left;
              }
              th {
                  background-color: #f2f2f2;
              }
              .total {
                  border: 1px solid black;
                  width: 50%;
                  margin: 20px auto;
                  background-color: #f2f2f2;
                  padding: 8px;
                  font-weight: 800;
              }
          </style>
      </head>
      <body>
          <table>
              <tr>
                  <th>Node</th>
                  <th>Current</th>
                  <th>Volt</th>
                  <th>Watt</th>
              </tr>
      """
      
      # Add dictionary items to table
      # print(data)
      for key, value in data.items():
          # print(value)
          html_content += f"""
              <tr>
                  <td>{key}</td>
                  <td>{value["current"]}</td>
                  <td>{value["volt"]}</td>
                  <td>{value["watt"]}</td>
              </tr>
          """
      
      html_content += f"""
          </table>
      <div class='total'>Total: {total}</div>
      </body>
      </html>
      """

      return html_content

  def do_GET(self):
      res = run(["vcgencmd","pmic_read_adc"], capture_output=True)
      lines = res.stdout.decode("utf-8").splitlines()
      data = {}
      sum_watt = 0

      # add volt and current
      for line in lines:
        res = re.search('([A-Z_0-9]+)_[VA] (current|volt)\(([0-9]+)\)=([0-9.]+)', line)
        if res.group(1) in data:
          data[res.group(1)][res.group(2)] = res.group(4)
          watt = float(data[res.group(1)]["current"]) * float(data[res.group(1)]["volt"])
          data[res.group(1)]['watt'] = watt
          sum_watt += watt
        else:
          data[res.group(1)] = { res.group(2): res.group(4) } 

      data["EXT5V"]["current"] = ""
      data["EXT5V"]["watt"] = ""
      data["BATT"]["current"] = ""
      data["BATT"]["watt"] = ""
      
      html_content = self.get_HTML(data, sum_watt)
      
      # Send response
      self.send_response(200)
      self.send_header('Content-type', 'text/html')
      self.end_headers()
      
      # Write HTML content
      self.wfile.write(html_content.encode('utf-8'))

port=9090
print(f'Starting server on port {port}...')
httpd = HTTPServer(('', port), DictionaryHandler)
httpd.serve_forever()
