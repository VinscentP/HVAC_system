import time
from gpiozero import LED,MotionSensor
import Freenove_DHT11 as DHT
import requests, json
from gpiozero import Button, LED, PWMLED
from LCD1602 import CharLCD1602
from datetime import datetime


fire_alarm_led = PWMLED(25)     #PWMLED for fire alarm
ledPin = 18                     #LED pin for PIR sensor
sensorPin = 17                  #pin for PIR sensor
led = LED(ledPin)
sensor = MotionSensor(sensorPin)    #define sensor
sensor.wait_for_no_motion()         #wait for no motion function for sensor
ambient_light_on = False            #boolean variable to keep track of LED for PIR sensor


DHTLIB_OK = 0          
DHTPin = 26                         #pin of DHT11
MAX_HISTORY_LENGTH = 3              #used to keep track of amount of temperatures read (assigned as 3)
dht = DHT.DHT(DHTPin)               #create a DHT class object
temperature_history = []            #array to store temperature values


api_key = "ec9c24fddfbce7da325d0d35cd03245a"
base_url = "http://api.openweathermap.org/data/2.5/weather?"
city_name = "Irvine"
complete_url = base_url + "appid=" + api_key + "&q=" + city_name


desired_temp = 27       #desired temp in C
inc_button = Button(13, pull_up=True, bounce_time=0.01)      #define button to increment temp
dec_button = Button(21, pull_up=True, bounce_time=0.01)      #define button to decrement temp
ac_led = LED(5)                                              #ac led
heater_led = LED(6)                                          #heater led


door_button = Button(19, pull_up=True, bounce_time=0.01)    #define button for door
door_open = False                                           #boolean variable keeps track of when door is open


fire_button = Button(20, pull_up=True, bounce_time=0.01)    #define button for fire activation
fire_mode = False                                           #boolean variable keeps track of when there is fire


lcd1602 = CharLCD1602()      #define LCD


#reads the current temperature using the DHT and averages the latest 3 temperatures read
def read_temperature():
  for i in range(0,15):        
      temperature_result = dht.readDHT11()    
      if temperature_result == DHTLIB_OK:      
          print("DHT11,OK!")
          break
      time.sleep(1)
  temp = dht.getTemperature()                
  temperature_history.append(temp)
  if len(temperature_history) > MAX_HISTORY_LENGTH:
      temperature_history.pop(0)
  average_temp = 0.0
  average_temp = sum(temperature_history) / len(temperature_history)
  time.sleep(2)
  return average_temp


#gets the humidity from the weatherAPI
def read_humidity(complete_url):
  response = requests.get(complete_url)
  x = response.json()
  if x["cod"] != "404":
      humidity = x["main"]["humidity"]
      return humidity
  else:
      print("City not found.")
      return None
   
#function to increment temperature
def inc_desired_temp():
  global desired_temp
  if desired_temp <= 35:
      desired_temp+=1
      print(f"Desired Temp: {desired_temp}")


#function to decrement temperature
def dec_desired_temp():
  global desired_temp
  if desired_temp > 18:
      desired_temp-=1
      print(f"Desired Temp: {desired_temp}")


#returns strings so when hvac announcement is called it can be displayed on the LCD based on boolean variables
def update_hvac(weather_index):
  global desired_temp
  if door_open:
      print("Door or Window is open, turning HVAC OFF")
      ac_led.off()
      heater_led.off()
      #hvac_announcement("Turning HVAC OFF")
      return "OFF"
  if weather_index >= desired_temp + 3:
      print("AC ON")
      ac_led.on()
      heater_led.off()
      #hvac_announcement("AC ON")
      return "AC"
  elif weather_index <= desired_temp - 3:
      print("HEATER ON")
      ac_led.off()
      heater_led.on()
      #hvac_announcement("HEATER ON")
      return "HEAT"
  else:
      print("HVAC is off")
      ac_led.off()
      heater_led.off()
      #hvac_announcement("Turning HVAC OFF")
      return "OFF"
 
#opens the door or closes door
def open_door():
  global door_open
  door_open = not door_open
  #led display and event logs for door status
  if door_open:
      print("Door opened.")
      hvac_announcement("DOOR/WINDOW OPEN")
      log_event("DOOR OPEN")
  else:
      print("Door closed.")
      hvac_announcement("DOOR/WINDOW CLOSE")
      log_event("DOOR CLOSED")


#function to simulate and turn on/off fire
def activate_fire():
  global fire_mode
  fire_mode = not fire_mode
  #PWM LED for fire alarm
  if fire_mode:
      fire_alarm_led.pulse(fade_in_time=0.5, fade_out_time=0.5)
  else:
      fire_alarm_led.off()


#LED display function
def display_lcd(desired_temp, weather_index, hvac_status, ambient_light_on):
  global door_open
  lcd1602.clear()
  # Door status
  door_status = "O" if door_open else "C"
  light_status = "ON" if ambient_light_on else "OFF"


  line1 = f"{desired_temp}/{weather_index}".ljust(12) + f"Dr:{door_status}"   #top line of the LCD displaying temperature and door status
  line2 = f"H:{hvac_status}".ljust(11) + f"L:{light_status}"                  #bottom line of LCD displaying hvac and light status


  lcd1602.write(0, 0, line1)
  lcd1602.write(0, 1, line2)


#announcement clears the LCD and displays message for 3 seconds
def hvac_announcement(announcement):
  lcd1602.clear()
  lcd1602.write(0, 0, announcement)
  time.sleep(3)


#fire alarm function that turns off HVAC when temperature is above 35 C and also displays message
def fire_alarm(weather_index):
  global door_open, heater_led, ac_led
  if weather_index > 35 or fire_mode:
      if not door_open:
          door_open = True
          print("Door opened due to fire.")
          log_event("DOOR OPEN (FIRE)")
      ac_led.off()
      heater_led.off()
     
      #pwm_value = 0.5
      #fire_alarm_led.pulse(fade_in_time=pwm_value, fade_out_time=pwm_value)


      lcd1602.clear()
      lcd1602.write(0, 0, "EMERGENCY FIRE")
      time.sleep(3)


#function to get the current time
def get_time():
   return datetime.now().strftime("%H:%M:%S")


#function that creates a file and writes time and logged event
def log_event(event):
   timestamp = get_time()
   with open("log.txt", "a") as log_file:
       log_file.write(f"{timestamp} {event}\n")


def loop():
# Variables to hold the current and last states
  global ambient_light_on
  currentstate = False
  previousstate = False
  led_off_delay = 10
  last_hvac_status = None


  #event based buttons
  inc_button.when_pressed = inc_desired_temp    
  dec_button.when_pressed = dec_desired_temp
  door_button.when_pressed = open_door
  fire_button.when_pressed = activate_fire
  while True:
# Read sensor state
      currentstate = sensor.motion_detected
# If the sensor is triggered
      if currentstate == True and previousstate == False:
          print("Motion detected!")
          led.on()
          ambient_light_on = True
          last_motion_time = time.time()
          previousstate = True
          log_event("LIGHTS ON")
      else:
          #if statement to keep track of how long pir led is on and executing after led is off
          if previousstate and (time.time() - last_motion_time) > led_off_delay:  
              led.off()
              ambient_light_on = False
              previousstate = False
              log_event("LIGHTS OFF")
   
      current_temp = read_temperature()               #get current temperature
      current_humidity = read_humidity(complete_url)  #get current humidity
      #weather_index = round(current_temp + 0.05 * current_humidity)
   
      if fire_mode:
          weather_index = 36
      else:
          weather_index = round(current_temp + 0.05 * current_humidity)
      fire_alarm(weather_index)
   
      hvac_status = update_hvac(weather_index)
      display_lcd(desired_temp, weather_index, hvac_status, ambient_light_on)


      if hvac_status != last_hvac_status:
          if hvac_status == "OFF":
              hvac_announcement("HVAC OFF")
              log_event("HVAC OFF")
          else:
              hvac_announcement(f"{hvac_status} ON")
              log_event(f"HVAC {hvac_status}")
          last_hvac_status = hvac_status


      display_lcd(desired_temp, weather_index, hvac_status, ambient_light_on)
      print("Average Temperature : %.2f \n" %current_temp)
      print("Humidity: %.2f \n" %current_humidity)
      print("Weather Index:", weather_index)
   
#cleanup
def destroy():
  led.close()
  sensor.close()
  ac_led.close()
  heater_led.close()
  inc_button.close()
  dec_button.close()
  door_button.close()
  fire_button.close()


if __name__ == '__main__':
  lcd1602.init_lcd()
  print ('Program is starting ... ')
  try:
      loop()
  except KeyboardInterrupt:
      exit()

























































































































































































































































































































































