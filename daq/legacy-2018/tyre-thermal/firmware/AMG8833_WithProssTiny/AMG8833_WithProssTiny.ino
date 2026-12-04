#include "AMG8833.h"

#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// If using software SPI, define CLK and MOSI
#define OLED_CLK 13
#define OLED_MOSI 11

// These are neede for both hardware & softare SPI
#define OLED_CS 5
#define OLED_RESET 6
#define OLED_DC 2

// this is software SPI, slower but any pins
//Adafruit_SSD1306 display(OLED_MOSI, OLED_CLK, OLED_DC, OLED_RESET, OLED_CS);

// this is for hardware SPI, fast! but fixed oubs
Adafruit_SSD1306 display(OLED_DC, OLED_RESET, OLED_CS);



AMG8833 amg;
float temp[64];

float avgTemp=0;

void setup() {
  Serial.begin(115200);

 display.begin();
  display.fillScreen(BLACK);
  display.display();

  display.setCursor(0, 0);
    display.setTextColor(WHITE);
    display.setTextSize(2);
    display.println("TeamSHARK");
    display.setTextColor(WHITE);
    display.setTextSize(1);
    display.println("Racing");
    display.println();display.println("UOM");
    display.println("(C)SKcreations");
    display.display();

  
  delay(500);
  //Serial.println("done");
  amg.initialize();
  
  //Serial.println("initialized");

}

void loop() {
  display.clearDisplay();
  //Serial.println("running");
  //Serial.println(amg.readThermistor());
  delay(10);
  amg.readGrid(temp);
  //Serial.println("running2");
  display.setCursor(75, 0);
  display.setTextColor(WHITE);
  display.print("Tavg: ");display.println(int(avgTemp));
  threshold_printer(temp, 28.0);
  Serial.println("N");// Serial.println(avgTemp);
  display.display();
}

void threshold_printer(float* data, float threshold){
  char message[200];
  int rad;
  avgTemp=0;
  uint8_t count = 0;
  uint8_t element_count = 0;
  for (uint8_t x=0; x<8; x++){
    for (uint8_t y=0; y<8; y++){
      rad = map (data[x*8+y],25,45,0,6);
      Serial.print(data[x*8+y]);Serial.print(",");
      
      //display.fillCircle(64-y*8, 4+x*8, rad, WHITE);
      //display.fillRect(56-y*8, x*8, rad*2,rad*2, WHITE);
      avgTemp=avgTemp+data[x*8+y];
      if (data[x*8+y]>threshold) {message[count] = '*';display.fillCircle(64-y*8, 4+x*8, rad, WHITE);}
      else message[count] = ' ';
      count ++;
      message[count]=' ';
      count++;
    }
    Serial.print('\n');
    message[count]='\n';
    count++; 
  }
  avgTemp= avgTemp/64;
  message[count] = '\0';
  //Serial.println(message);
}

