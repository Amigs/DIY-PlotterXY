#include <Arduino.h>
#include <Servo.h>
#include <math.h>

// ======== Pines (ajusta a tu hardware) ========
const int stepPinX = 6;
const int dirPinX = 5;
const int limitSwitchPinX = 7;  // NC/NO con PULLUP

const int stepPinY = 2;
const int dirPinY = 3;
const int limitSwitchPinY = 4;

const int servoPin = 9;

// ======== Área y cinemática ========
const long TOTAL_STEPS = 3960;      // recorrido total desde HOME por eje
const float AXIS_TRAVEL_MM = 35.0;  // mm de recorrido físico
const float STEPS_PER_MM = (float)TOTAL_STEPS / AXIS_TRAVEL_MM;

// ======== Servo ========
const int PEN_UP_ANGLE = 20;
const int PEN_DOWN_ANGLE = 10;

// ======== Timing ========
const int STEP_PULSE_US = 2;
volatile int stepDelayUs = 2000;  // ajustado por F
const int STEP_DELAY_US_MIN = 200;
const int STEP_DELAY_US_MAX = 20000;

// ======== Feeds por defecto ========
const float FEED_RAPID_MM_MIN = 3000.0;  // G0
const float FEED_DRAW_MM_MIN = 1200.0;   // G1 si no hay F

// ======== Estado ========
Servo penHandler;
long currentX = 0;        // pasos
long currentY = 0;        // pasos
bool absolutePos = true;  // G90/G91
bool unitsMM = true;      // G21
bool penIsDown = false;

// ======== G-code parsing ========
struct GCodeCommand {
  char type;  // 'G' o 'M'
  int code;   // 0,1,21,28,90,91,114...
  bool hasX, hasY, hasF, hasS;
  float X, Y;  // mm si G21
  float F;     // mm/min
  int S;       // para servo u otros
};

GCodeCommand parseGCode(const String& line);
void executeGCode(const GCodeCommand& cmd);

// ======== Movimiento ========
void setFeedrate(float feed_mm_min);
void moveRapidAbs(long xSteps, long ySteps);
void moveLinearAbs(long xSteps, long ySteps, bool hasF, float F_mm_min);
void drawLine(long dx, long dy);
bool canStep(long pos);

// ======== Bajo nivel ========
void pulseStepX();
void pulseStepY();
void setDirX(bool positive);
void setDirY(bool positive);

// ======== Utilidades ========
long mmToSteps(float mm) {
  return lroundf(mm * STEPS_PER_MM);
}
float stepsToMm(long steps) {
  return steps / STEPS_PER_MM;
}

// ======== Pluma & Home ========
void penDown();
void penUp();
void homing();

// --------------------------------------------------
void setup() {
  Serial.begin(115200);

  pinMode(stepPinX, OUTPUT);
  pinMode(dirPinX, OUTPUT);
  pinMode(limitSwitchPinX, INPUT_PULLUP);

  pinMode(stepPinY, OUTPUT);
  pinMode(dirPinY, OUTPUT);
  pinMode(limitSwitchPinY, INPUT_PULLUP);

  penHandler.attach(servoPin);
  penUp();

  Serial.println(">> Ready for G-code");
  Serial.print(">> Steps/mm: ");
  Serial.println(STEPS_PER_MM, 3);
}

void loop() {
  if (!Serial.available()) return;
  String line = Serial.readStringUntil('\n');
  line.trim();
  if (line.length() == 0) return;
  GCodeCommand cmd = parseGCode(line);
  executeGCode(cmd);
}

// --------------------------------------------------
GCodeCommand parseGCode(const String& line) {
  GCodeCommand cmd = { 0, -1, false, false, false, false, 0, 0, 0.0, 0 };
  int i = 0, next = line.indexOf(' ', i);
  String head = next < 0 ? line : line.substring(i, next);
  head.trim();
  if (head.length() >= 1) {
    cmd.type = head.charAt(0);
    cmd.code = head.substring(1).toInt();
  }
  i = (next < 0 ? line.length() : next + 1);
  while (i < line.length()) {
    while (i < line.length() && line.charAt(i) == ' ') i++;
    next = line.indexOf(' ', i);
    String param = next < 0 ? line.substring(i) : line.substring(i, next);
    param.trim();
    if (param.length() >= 2) {
      char P = param.charAt(0);
      String V = param.substring(1);
      switch (P) {
        case 'X':
          cmd.X = V.toFloat();
          cmd.hasX = true;
          break;
        case 'Y':
          cmd.Y = V.toFloat();
          cmd.hasY = true;
          break;
        case 'F':
          cmd.F = V.toFloat();
          cmd.hasF = true;
          break;
        case 'S':
          cmd.S = V.toInt();
          cmd.hasS = true;
          break;
        default: break;
      }
    }
    if (next < 0) break;
    i = next + 1;
  }
  return cmd;
}

void executeGCode(const GCodeCommand& cmd) {
  bool ok = true;
  if (cmd.type == 'G') {
    switch (cmd.code) {
      case 21: unitsMM = true; break;       // G21 mm
      case 90: absolutePos = true; break;   // G90 absoluto
      case 91: absolutePos = false; break;  // G91 relativo
      case 28: homing(); break;             // G28 home
      case 0:                               // G0 rápido
      case 1:
        {  // G1 lineal
          long targetX = currentX, targetY = currentY;
          auto toSteps = [&](float v) -> long {
            return unitsMM ? mmToSteps(v) : lroundf(v);
          };
          if (absolutePos) {
            if (cmd.hasX) targetX = toSteps(cmd.X);
            if (cmd.hasY) targetY = toSteps(cmd.Y);
          } else {
            if (cmd.hasX) targetX = currentX + toSteps(cmd.X);
            if (cmd.hasY) targetY = currentY + toSteps(cmd.Y);
          }
          targetX = constrain(targetX, 0, TOTAL_STEPS);
          targetY = constrain(targetY, 0, TOTAL_STEPS);
          if (cmd.code == 0) moveRapidAbs(targetX, targetY);
          else moveLinearAbs(targetX, targetY, cmd.hasF, cmd.F);
        }
        break;
      case 114:
        Serial.print("X:");
        Serial.print(currentX);
        Serial.print(" Y:");
        Serial.print(currentY);
        Serial.print(" (");
        Serial.print(stepsToMm(currentX), 2);
        Serial.print(", ");
        Serial.print(stepsToMm(currentY), 2);
        Serial.println(" mm)");
        break;
      default: ok = false; break;
    }
  } else if (cmd.type == 'M') {
    switch (cmd.code) {
      case 3: penDown(); break;  // M3 pluma abajo
      case 5: penUp(); break;    // M5 pluma arriba
      case 114:
        Serial.print("X:");
        Serial.print(currentX);
        Serial.print(" Y:");
        Serial.print(currentY);
        Serial.print(" (");
        Serial.print(stepsToMm(currentX), 2);
        Serial.print(", ");
        Serial.print(stepsToMm(currentY), 2);
        Serial.println(" mm)");
        break;
      default: ok = false; break;
    }
  } else {
    ok = false;
  }
  Serial.println(ok ? "ok" : "error: unknown");
}

void homing() {
  setDirX(false);
  while (digitalRead(limitSwitchPinX) == HIGH) pulseStepX();
  setDirY(false);
  while (digitalRead(limitSwitchPinY) == HIGH) pulseStepY();
  currentX = 0;
  currentY = 0;
  Serial.println(">> Homing done");
}

void setFeedrate(float feed_mm_min) {
  if (feed_mm_min <= 0) return;
  float steps_per_s = (feed_mm_min * STEPS_PER_MM) / 60.0f;
  if (steps_per_s < 1.0f) steps_per_s = 1.0f;
  float us_per_step = 1000000.0f / steps_per_s;
  int us = (int)us_per_step;
  us = constrain(us, STEP_DELAY_US_MIN, STEP_DELAY_US_MAX);
  stepDelayUs = us;
}

void moveRapidAbs(long xSteps, long ySteps) {
  setFeedrate(FEED_RAPID_MM_MIN);
  drawLine(xSteps - currentX, ySteps - currentY);
}

void moveLinearAbs(long xSteps, long ySteps, bool hasF, float F_mm_min) {
  if (hasF) setFeedrate(F_mm_min);
  else setFeedrate(FEED_DRAW_MM_MIN);
  drawLine(xSteps - currentX, ySteps - currentY);
}

void drawLine(long dx, long dy) {
  long adx = labs(dx), ady = labs(dy);
  int signX = (dx >= 0) ? 1 : -1;
  int signY = (dy >= 0) ? 1 : -1;
  setDirX(signX > 0);
  setDirY(signY > 0);

  long err = adx - ady;
  long x = 0, y = 0;
  while (x != dx || y != dy) {
    long e2 = err << 1;
    if (e2 > -ady) {
      if (!canStep(currentX + signX)) {
        Serial.println("error: limit X");
        break;
      }
      err -= ady;
      x += signX;
      pulseStepX();
      currentX += signX;
    }
    if (e2 < adx) {
      if (!canStep(currentY + signY)) {
        Serial.println("error: limit Y");
        break;
      }
      err += adx;
      y += signY;
      pulseStepY();
      currentY += signY;
    }
  }
}

void setDirX(bool positive) {
  digitalWrite(dirPinX, positive ? HIGH : LOW);
}
void setDirY(bool positive) {
  digitalWrite(dirPinY, positive ? HIGH : LOW);
}

void pulseStepX() {
  digitalWrite(stepPinX, HIGH);
  delayMicroseconds(STEP_PULSE_US);
  digitalWrite(stepPinX, LOW);
  delayMicroseconds(stepDelayUs);
}
void pulseStepY() {
  digitalWrite(stepPinY, HIGH);
  delayMicroseconds(STEP_PULSE_US);
  digitalWrite(stepPinY, LOW);
  delayMicroseconds(stepDelayUs);
}

bool canStep(long pos) {
  return (pos >= 0 && pos <= TOTAL_STEPS);
}

void penDown() {
  penHandler.write(PEN_DOWN_ANGLE);
  penIsDown = true;
  delay(180);
}
void penUp() {
  penHandler.write(PEN_UP_ANGLE);
  penIsDown = false;
  delay(180);
}