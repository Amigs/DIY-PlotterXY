#include <Arduino.h>
#include <Servo.h>
#include <math.h>
#include <U8g2lib.h>

// ======== Pines (ajusta a tu hardware) ========
const uint8_t stepPinX = 6;
const uint8_t dirPinX = 5;
const uint8_t limitSwitchPinX = 7; // NC/NO con PULLUP

const uint8_t stepPinY = 2;
const uint8_t dirPinY = 3;
const uint8_t limitSwitchPinY = 4;

const uint8_t servoPin = 9;

// ======== Configuración del buffer serial ========
U8G2_SSD1306_128X64_NONAME_1_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE);
static uint8_t ui_progress = 0;

// ======== Área y cinemática ========
const long TOTAL_STEPS = 3950;     // recorrido total desde HOME por eje
const float AXIS_TRAVEL_MM = 35.0; // mm de recorrido físico
const float STEPS_PER_MM = (float)TOTAL_STEPS / AXIS_TRAVEL_MM;

// ======== Servo ========
const uint8_t PEN_UP_ANGLE = 20;
const uint8_t PEN_DOWN_ANGLE = 10;

// ======== Timing ========
const int STEP_PULSE_US = 2;
volatile int stepDelayUs = 2000; // ajustado por F
const int STEP_DELAY_US_MIN = 200;
const int STEP_DELAY_US_MAX = 20000;

// ======== Feeds por defecto ========
const float FEED_RAPID_MM_MIN = 1800.0f; // 3000.0f;  // G0
const float FEED_DRAW_MM_MIN = 600.0f;   // 1200.0f;   // G1 si no hay F

// Límites duros de feed (mm/min)
const float FEED_MAX_MM_MIN = 1800.0f;
const float FEED_MIN_MM_MIN = 60.0f;

// ======== Estado ========
Servo penHandler;
long currentX = 0;       // pasos
long currentY = 0;       // pasos
bool absolutePos = true; // G90/G91
bool unitsMM = true;     // G21
bool penIsDown = false;
float lastFeedG1 = FEED_DRAW_MM_MIN;

// ======== G-code parsing ========
struct GCodeCommand
{
  char type; // 'G' o 'M'
  int code;  // 0,1,21,28,90,91,114...
  bool hasX, hasY, hasF, hasS;
  float X, Y; // mm si G21
  float F;    // mm/min
  int S;      // para servo u otros
};

GCodeCommand parseGCode(const String &line);
void executeGCode(const GCodeCommand &cmd);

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

// ======== Pluma & Home ========
void penDown();
void penUp();
void homing();

// ======== Ui Drawing ========
static void ui_draw_progress(uint8_t p);
static void ui_show_done();

// ======== Utilidades ========
long mmToSteps(float mm) { return lroundf(mm * STEPS_PER_MM); }
float stepsToMm(long steps) { return steps / STEPS_PER_MM; }

// --------------------------------------------------
void setup()
{
  Serial.begin(115200);

  pinMode(stepPinX, OUTPUT);
  pinMode(dirPinX, OUTPUT);
  pinMode(limitSwitchPinX, INPUT_PULLUP);

  pinMode(stepPinY, OUTPUT);
  pinMode(dirPinY, OUTPUT);
  pinMode(limitSwitchPinY, INPUT_PULLUP);

  penHandler.attach(servoPin);
  penUp();

  u8g2.begin();
  u8g2.setBusClock(400000);
  ui_draw_progress(0);

  Serial.println(F(">> Ready for G-code"));
  Serial.print(F(">> Steps/mm: "));
  Serial.println(STEPS_PER_MM, 3);
}

void loop()
{
  if (!Serial.available())
    return;
  String line = Serial.readStringUntil('\n');
  line.trim();
  if (line.length() == 0)
    return;
  GCodeCommand cmd = parseGCode(line);
  executeGCode(cmd);
}

// --------------------------------------------------
GCodeCommand parseGCode(const String &line)
{
  GCodeCommand cmd = {0, -1, false, false, false, false, 0, 0, 0.0, 0};
  int i = 0, next = line.indexOf(' ', i);
  String head = next < 0 ? line : line.substring(i, next);
  head.trim();
  if (head.length() >= 1)
  {
    cmd.type = head.charAt(0);
    cmd.code = head.substring(1).toInt();
  }
  i = (next < 0 ? line.length() : next + 1);
  while (i < line.length())
  {
    while (i < line.length() && line.charAt(i) == ' ')
      i++;
    next = line.indexOf(' ', i);
    String param = next < 0 ? line.substring(i) : line.substring(i, next);
    param.trim();
    if (param.length() >= 2)
    {
      char P = param.charAt(0);
      String V = param.substring(1);
      switch (P)
      {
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
      case 'P':
        cmd.S = V.toInt();
        cmd.hasS = true;
        break;
      default:
        break;
      }
    }
    if (next < 0)
      break;
    i = next + 1;
  }
  return cmd;
}

void executeGCode(const GCodeCommand &cmd)
{
  bool ok = true;
  if (cmd.type == 'G')
  {
    switch (cmd.code)
    {
    case 21:
      unitsMM = true;
      break; // G21 mm
    case 90:
      absolutePos = true;
      break; // G90 absoluto
    case 91:
      absolutePos = false;
      break; // G91 relativo
    case 28:
      homing();
      break; // G28 home
    case 0:  // G0 rápido
    case 1:
    { // G1 lineal
      long targetX = currentX, targetY = currentY;
      auto toSteps = [&](float v) -> long
      { return unitsMM ? mmToSteps(v) : lroundf(v); };
      if (absolutePos)
      {
        if (cmd.hasX)
          targetX = toSteps(cmd.X);
        if (cmd.hasY)
          targetY = toSteps(cmd.Y);
      }
      else
      {
        if (cmd.hasX)
          targetX = currentX + toSteps(cmd.X);
        if (cmd.hasY)
          targetY = currentY + toSteps(cmd.Y);
      }
      targetX = constrain(targetX, 0, TOTAL_STEPS);
      targetY = constrain(targetY, 0, TOTAL_STEPS);
      if (cmd.code == 0)
        moveRapidAbs(targetX, targetY);
      else
        moveLinearAbs(targetX, targetY, cmd.hasF, cmd.F);
    }
    break;
    default:
      ok = false;
      break;
    }
  }
  else if (cmd.type == 'M')
  {
    switch (cmd.code)
    {
    case 3:
      penDown();
      break;
    case 5:
      penUp();
      break;
    case 73:
    { // M73 Pnn  (progreso 0..100)
      if (cmd.hasS)
      {
        int p = constrain(cmd.S, 0, 100);
        if ((uint8_t)p != ui_progress)
        { // Redibuja solo si cambió
          ui_progress = (uint8_t)p;
          ui_draw_progress(ui_progress);
          if (ui_progress >= 100)
            ui_show_done();
        }
      }
    }
    break;
    case 114:
    {
      float xmm = stepsToMm(currentX);
      float ymm = stepsToMm(currentY);
      Serial.print(F("POS X:"));
      Serial.print(xmm, 3);
      Serial.print(F(" Y:"));
      Serial.println(ymm, 3);
    }
    break;
    default:
      ok = false;
      break;
    }
  }
  else
  {
    ok = false;
  }
  Serial.println(ok ? F("ok") : F("error: unknown"));
}

void homing()
{
  setDirX(false);
  while (digitalRead(limitSwitchPinX) == HIGH)
    pulseStepX();
  setDirY(false);
  while (digitalRead(limitSwitchPinY) == HIGH)
    pulseStepY();
  currentX = 0;
  currentY = 0;
  Serial.println(F(">> Homing done"));
}

void setFeedrate(float feed_mm_min)
{
  if (feed_mm_min <= 0)
    return;

  // Limita la F pedida a un rango seguro
  if (feed_mm_min < FEED_MIN_MM_MIN)
    feed_mm_min = FEED_MIN_MM_MIN;
  if (feed_mm_min > FEED_MAX_MM_MIN)
    feed_mm_min = FEED_MAX_MM_MIN;

  // Convierte mm/min a pasos/segundo
  float steps_per_s = (feed_mm_min * STEPS_PER_MM) / 60.0f;
  if (steps_per_s < 1.0f)
    steps_per_s = 1.0f;

  //  Pasa a microsegundos por paso y respeta límites de tiempo
  float us_per_step_f = 1000000.0f / steps_per_s;
  int us = (int)(us_per_step_f + 0.5f);

  if (us < STEP_DELAY_US_MIN)
    us = STEP_DELAY_US_MIN;
  if (us > STEP_DELAY_US_MAX)
    us = STEP_DELAY_US_MAX;

  stepDelayUs = us;
}

void moveRapidAbs(long xSteps, long ySteps)
{
  setFeedrate(FEED_RAPID_MM_MIN);
  drawLine(xSteps - currentX, ySteps - currentY);
}

void moveLinearAbs(long xSteps, long ySteps, bool hasF, float F_mm_min)
{
  if (hasF && F_mm_min > 0)
    lastFeedG1 = F_mm_min; // memoriza F si vino en la línea
  setFeedrate(lastFeedG1); // usa la última F válida
  drawLine(xSteps - currentX, ySteps - currentY);
}

void drawLine(long dx, long dy)
{
  long adx = labs(dx), ady = labs(dy);
  int signX = (dx >= 0) ? 1 : -1;
  int signY = (dy >= 0) ? 1 : -1;
  setDirX(signX > 0);
  setDirY(signY > 0);

  long err = adx - ady;
  long x = 0, y = 0;
  while (x != dx || y != dy)
  {
    long e2 = err << 1;
    if (e2 > -ady)
    {
      if (!canStep(currentX + signX))
      {
        Serial.println("error: limit X");
        break;
      }
      err -= ady;
      x += signX;
      pulseStepX();
      currentX += signX;
    }
    if (e2 < adx)
    {
      if (!canStep(currentY + signY))
      {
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

void setDirX(bool positive) { digitalWrite(dirPinX, positive ? HIGH : LOW); }
void setDirY(bool positive) { digitalWrite(dirPinY, positive ? HIGH : LOW); }

void pulseStepX()
{
  digitalWrite(stepPinX, HIGH);
  delayMicroseconds(STEP_PULSE_US);
  digitalWrite(stepPinX, LOW);
  delayMicroseconds(stepDelayUs);
}
void pulseStepY()
{
  digitalWrite(stepPinY, HIGH);
  delayMicroseconds(STEP_PULSE_US);
  digitalWrite(stepPinY, LOW);
  delayMicroseconds(stepDelayUs);
}

bool canStep(long pos) { return (pos >= 0 && pos <= TOTAL_STEPS); }

void penDown()
{
  penHandler.write(PEN_DOWN_ANGLE);
  penIsDown = true;
  delay(180);
}
void penUp()
{
  penHandler.write(PEN_UP_ANGLE);
  penIsDown = false;
  delay(180);
}

static void ui_draw_progress(uint8_t p)
{
  const int bx = 10, by = 30, bw = 108, bh = 12;

  u8g2.firstPage();
  do
  {
    // Título
    u8g2.setFont(u8g2_font_helvR10_tf);
    int16_t w = u8g2.getStrWidth("Dibujando...");
    u8g2.drawStr((128 - w) / 2, 18, "Dibujando...");

    // Marco + relleno
    u8g2.drawFrame(bx, by, bw, bh);
    uint8_t fill = (uint8_t)((bw - 2) * p / 100);
    if (fill)
      u8g2.drawBox(bx + 1, by + 1, fill, bh - 2);

    // % centrado
    char buf[6];
    snprintf(buf, sizeof(buf), "%u%%", p);
    u8g2.setFont(u8g2_font_9x15_tf);
    int16_t asc = u8g2.getAscent();
    w = u8g2.getStrWidth(buf);
    u8g2.drawStr((128 - w) / 2, by + bh + 2 + asc, buf);
  } while (u8g2.nextPage());
}
static void ui_show_done()
{
  u8g2.firstPage();
  do
  {
    u8g2.setFont(u8g2_font_helvR10_tf);
    int16_t w = u8g2.getStrWidth("Dibujo completo");
    u8g2.drawStr((128 - w) / 2, 32, "Dibujo completo");
  } while (u8g2.nextPage());
}