import tkinter as tk
from pycaw.pycaw import AudioUtilities, IAudioMeterInformation, EDataFlow, ERole
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
import time
from PIL import Image, ImageTk, ImageDraw
import math
from collections import deque
import sys
import configparser
import os
import winsound
import pyaudio


# --- Настройки по умолчанию ---
default_settings = {
    'VERSION': '1.8',
    'WINDOW_WIDTH': 14,
    'WINDOW_HEIGHT': 300,
    'LEVEL_HIGH_OFFSET': 47,
    'opacity': 0.8,
    'scale_factor': 1.0,
    'min_db': -96,
    'min_line': 0.000016,
    'PEAK_DOWND': 4.0,
    'RMS_PEAK_DOWN': 0.4,
    'drop_rate': 0.004,
    'BUFFER_SIZE_MS': 3000,
    'SAMPLE_RATE_MS': 100,
    'DISPLAY_MODE': 'linear',
    'input_device': 'default',  # Новая опция для выбора устройства

}

default_colors = {
    'BG_COLOR': 'black',
    'LEVEL_COLOR': 'forestgreen',
    'LEVEL_OUTLINE_COLOR': 'darkgreen',
    'PEAK_COLOR': 'red',
    'PEAK_OUTLINE_COLOR': 'red',
    'RMS_PEAK_COLOR': 'yellow',
    'RMS_PEAK_OUTLINE_COLOR': 'gold',
    'BUTTON_TEXT_COLOR': 'white',
    'BUTTON_RMS_TEXT_COLOR': 'yellow',
    'grid_color': 'gray',
    'text_size': 6,  #вычисляется из ширины
}

# --- Функция для создания файла INI с настройками по умолчанию ---
def create_default_ini(filename="analoglevel.ini"):
    config = configparser.ConfigParser()
    config.optionxform = str  # сохраняем регистр ключей
    config['Settings'] = default_settings
    config['Colors'] = default_colors

    try:
        with open(filename, 'w', encoding='utf-8') as configfile:
            config.write(configfile)
        print(f"Created default configuration file: '{filename}'.")
    except Exception as e:
        print(f"Error creating configuration file: {e}")

# --- Функция для чтения настроек из INI-файла ---
def load_config(filename="analoglevel.ini"):
    if not os.path.exists(filename):
        print("Configuration file not found. Creating a new one with default values.")
        create_default_ini(filename)

    config = configparser.ConfigParser()
    config.optionxform = str  # сохраняем регистр ключей при чтении
    config.read(filename, encoding='utf-8')

    loaded_config = {**default_settings, **default_colors}

    # Обновляем значения из INI-файла (без учета регистра ключей)
    for section in ('Settings', 'Colors'):
        if section not in config:
            continue
        for key, raw_value in config[section].items():
            # Находим «каноническое» имя ключа в loaded_config (case-insensitive)
            canon_key = next((k for k in loaded_config.keys() if k.lower() == key.lower()), None)
            if not canon_key:
                # Неизвестный ключ — можно залогировать и пропустить
                print(f"Unknown key in [{section}]: {key}")
                continue

            current = loaded_config[canon_key]
            try:
                if isinstance(current, bool):
                    loaded_config[canon_key] = config.getboolean(section, key)
                elif isinstance(current, int) and not isinstance(current, bool):
                    loaded_config[canon_key] = int(raw_value)
                elif isinstance(current, float):
                    loaded_config[canon_key] = float(raw_value)
                else:
                    loaded_config[canon_key] = raw_value
            except ValueError as e:
                print(f"Bad value for {section}.{key}='{raw_value}', keeping default ({canon_key}={current}): {e}")

    return loaded_config
    
    
# --- Функция для создания временного изображения, если оригинальное не найдено
def create_placeholder_image(width, height):
    """
    Создает временное изображение-заглушку.
    """
    img = Image.new('RGB', (width, height), color = (32,32,32))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, width, height // 4), fill='grey')
    d.rectangle((0, height // 4, width, height * 2 // 4), fill=(32,32,32))
    d.rectangle((0, height * 3 // 4, width, height), fill='grey')
    
      # Рисуем стрелку вверх (^) в верхнем прямоугольнике
    arrow_size = min(width, height // 4) // 4 + 1  # Размер стрелки
    top_center_x = width // 2
    top_center_y = height // 8  # Центр верхнего прямоугольника
    
    # Координаты для стрелки вверх
    up_arrow_points = [
        (top_center_x - arrow_size, top_center_y + arrow_size // 2),  # Левая нижняя точка
        (top_center_x, top_center_y - arrow_size // 2),                # Верхняя центральная точка
        (top_center_x + arrow_size, top_center_y + arrow_size // 2)    # Правая нижняя точка
    ]
    d.line(up_arrow_points, fill='black', width=1)
    
    # Рисуем стрелку вниз (v) в нижнем прямоугольнике
    bottom_center_y = height - height // 7  # Центр нижнего прямоугольника
    
    # Координаты для стрелки вниз
    down_arrow_points = [
        (top_center_x - arrow_size, bottom_center_y - arrow_size // 2),  # Левая верхняя точка
        (top_center_x, bottom_center_y + arrow_size // 2),                # Нижняя центральная точка
        (top_center_x + arrow_size, bottom_center_y - arrow_size // 2)    # Правая верхняя точка
    ]
    d.line(down_arrow_points, fill='black', width=1)
    
    return img

# --- Загрузка настроек
config_vars = load_config()

# --- Присваиваем переменным значения из словаря настроек ---
VERSION = config_vars['VERSION']
WINDOW_WIDTH = config_vars['WINDOW_WIDTH']
WINDOW_HEIGHT = config_vars['WINDOW_HEIGHT']
LEVEL_HIGH = WINDOW_HEIGHT - config_vars['LEVEL_HIGH_OFFSET']
scale_factor = config_vars['scale_factor']
min_db = config_vars['min_db']
min_line = config_vars['min_line']
PEAK_DOWND = config_vars['PEAK_DOWND']
RMS_PEAK_DOWN = config_vars['RMS_PEAK_DOWN']
drop_rate = config_vars['drop_rate']
BUFFER_SIZE_MS = config_vars['BUFFER_SIZE_MS']
SAMPLE_RATE_MS = config_vars['SAMPLE_RATE_MS']
DISPLAY_MODE = config_vars['DISPLAY_MODE']

text_size = int(WINDOW_WIDTH / 2.8)
print(f"tsize: {text_size}")
if text_size >= 6 and text_size <= 7:
    grid_text_size = text_size - 1
else:
    if text_size <=5:
        text_size = 5
        grid_text_size = 4
    else:
        text_size = 7
        grid_text_size = 6
    
print(f"tsize: {text_size} | grid_text_size: {grid_text_size}")

# Линейный режим, все шкалы будут отображаться по линейной зависимости   
if len(sys.argv) > 1 and "-line" in sys.argv:
    DISPLAY_MODE = "linear"
elif len(sys.argv) > 1 and "-log" in sys.argv:
    DISPLAY_MODE = "log"
# Логарифмический режим (по умолчанию), все шкалы будут отображаться по логарифмической зависимости

# --- Переменные для "залипающего" пика (красная линия) ---
peak_level = 0.0
db_peak_level = 0.0
# --- Переменные для "залипающего" пика RMS (новая желтая линия) ---
rms_level = 0.0

rms_peak_level= 0.0
db_rms_level = 0.0
rms_log_peak = 0.0
# --- Переменные времени для плавного опускания пиков и вывода в консоль ---
last_peak_time = last_rms_peak_time = last_print = time.time()

# --- Буфер для накопления уровня для симуляции RMS ---
level_history = deque(maxlen=int(BUFFER_SIZE_MS / SAMPLE_RATE_MS))
last_sample_time = time.time()

# --- Переменная для времени последнего нажатия кнопки ---
last_button_press_time = 0

# --- Печать версии программы в начале ---

print(f"Analog Level Meter v{VERSION}")
print(f"Display mode: {DISPLAY_MODE}")


# Новое изменение: Глобальная переменная для потока
audio_stream = None
audio = None

def start_audio_stream():
    """
    Запускает фоновый аудиопоток для "пробуждения" микрофона.
    """
    global audio_stream, audio
    try:
        audio = pyaudio.PyAudio()
        # Открываем поток для микрофона.
        # Это заставляет драйвер работать и отправлять данные.
        audio_stream = audio.open(format=pyaudio.paInt16,
                                  channels=1,
                                  rate=48000,
                                  input=True,
                                  frames_per_buffer=1024)
        print("Audio stream started successfully.")
    except Exception as e:
        print(f"PyAudio stream error: {e}")

# --- Инициализация PyCAW для получения уровня звука ---
try:
    if config_vars['input_device'].lower() == 'input':
        # Новое изменение: Запускаем аудиопоток перед инициализацией PyCAW
        start_audio_stream()
        devices = AudioUtilities.GetMicrophone()
        print("Using default input device.")
    else:
        devices = AudioUtilities.GetSpeakers()
        print("Using default output device.")
        
    interface = devices.Activate(
        IAudioMeterInformation._iid_, CLSCTX_ALL, None)
    meter_info = cast(interface, POINTER(IAudioMeterInformation))
except Exception as e:
    print(f"SoundBlaster Error: {e}")
    # Если PyCAW не сработал, останавливаем аудиопоток
    if audio_stream and audio_stream.is_active():
        audio_stream.stop_stream()
        audio_stream.close()
    if audio:
        audio.terminate()
    exit()


#try:
#    devices = AudioUtilities.GetSpeakers()
#    interface = devices.Activate(
#        IAudioMeterInformation._iid_, CLSCTX_ALL, None)
#    meter_info = cast(interface, POINTER(IAudioMeterInformation))
#except Exception as e:
#   print(f"SoundBlaster Error: {e}")
#    exit()

# --- Настройка графического окна Tkinter ---
window = tk.Tk()
window.title("Уровень звука")
window.overrideredirect(True)
window.attributes('-topmost', True)
window.attributes('-alpha', config_vars['opacity'])
window.configure(bg=config_vars['BG_COLOR'])

window.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")

# --- Используем один Canvas для всего ---
canvas = tk.Canvas(window, width=WINDOW_WIDTH, height=WINDOW_HEIGHT, bg=config_vars['BG_COLOR'], highlightthickness=0)
canvas.pack()

# --- Создаем прямоугольники для индикатора и "залипающих" пиков ---
level_bar = canvas.create_rectangle(0, 0, WINDOW_WIDTH, WINDOW_HEIGHT, fill=config_vars['LEVEL_COLOR'], outline=config_vars['LEVEL_OUTLINE_COLOR'])
peak_bar = canvas.create_rectangle(0, 0, WINDOW_WIDTH, 1, fill=config_vars['PEAK_COLOR'], outline=config_vars['PEAK_OUTLINE_COLOR'])
rms_peak_bar = canvas.create_rectangle(0, 0, WINDOW_WIDTH, 1, fill=config_vars['RMS_PEAK_COLOR'], outline=config_vars['RMS_PEAK_OUTLINE_COLOR'])

# --- Новое изменение: переменные для хранения идентификаторов маркеров и текста ---
marker_ids = []
text_ids = []

# --- Новое изменение: Функция для отрисовки маркеров и текста ---
def draw_db_markers():
    global marker_ids, text_ids
    
    # Список уровней в dB для отображения маркеров
    db_markers = [ 3, 6, 12, 24, 48]
    
    # Очищаем старые маркеры перед отрисовкой новых
    for item_id in marker_ids + text_ids:
        canvas.delete(item_id)
    marker_ids.clear()
    text_ids.clear()
    
    for db in db_markers:
        normalized_level = 0
        if DISPLAY_MODE == "linear":
            # Расчет для линейного режима: конвертируем dB в линейный уровень
            # 10^(db/20)
            normalized_level = 10**(db * -1 / 20.0)
        else: # "log"
            # Расчет для логарифмического режима: используем логарифмическую формулу
            # (db - min_db) / (0 - min_db)
            normalized_level = (-db - min_db) / (0 - min_db)
            
        # Убедимся, что значение в диапазоне [0, 1]
        normalized_level = max(0, min(1, normalized_level))
        
        # Вычисляем координату Y на шкале
        y_pos = int(LEVEL_HIGH - (normalized_level * LEVEL_HIGH))
        
        # Рисуем серую линию
        line_id = canvas.create_line(0, y_pos, WINDOW_WIDTH // 1.75, y_pos, fill=config_vars['grid_color'], width=1)
        marker_ids.append(line_id)
        
        # Рисуем подпись
        text_id = canvas.create_text(WINDOW_WIDTH, y_pos, text=f"{db}", fill=config_vars['grid_color'], anchor="e", font=("Arial", grid_text_size))
        text_ids.append(text_id)

# --- Переменная для текста кнопки ---
middle_text = tk.StringVar()
middle_text.set(f"{scale_factor:.1f}")
new_text = tk.StringVar()
new_text.set(f"{db_rms_level:.1f}")

# --- Функции для кнопок ---

#Верхняя стрелка
def increase_scale():
    global scale_factor
    global last_button_press_time
    if scale_factor < 9.8:
        scale_factor += 0.2
        middle_text.set(f"{scale_factor:.1f}")
        last_button_press_time = time.time()
        print(f"Level Scale: {scale_factor:.1f}")
        
#middle button красный пик текст
def reset_scale():
    global scale_factor
    global peak_level
    global last_peak_time
    global last_rms_peak_time
    global last_button_press_time
    global level_history
    scale_factor = 1.0
    peak_level = 0.0
    rms_level = min_line   
    last_peak_time = time.time()
    last_rms_peak_time = time.time()
    level_history.clear()
    middle_text.set(f"{scale_factor:.1f}")
    last_button_press_time = time.time()
    print(f"Level Scale: {scale_factor:.1f}")
    
#Нижняя стрелка

def decrease_scale():
    global scale_factor
    global last_button_press_time
    if scale_factor > 0.2:
        scale_factor -= 0.1
        middle_text.set(f"{scale_factor:.1f}")
        last_button_press_time = time.time()
        print(f"Level Scale: {scale_factor:.1f}")

#RMS кнопка-текст       
def switch_line():
    global DISPLAY_MODE
    if DISPLAY_MODE == "log":
        DISPLAY_MODE = "linear"
        winsound.PlaySound("data//a3danaloglevel_h.wav", winsound.SND_ASYNC)
    else:
        DISPLAY_MODE = "log"
        winsound.PlaySound("data//a3danaloglevel_l.wav", winsound.SND_ASYNC)
    print(f"Switch mode to: {DISPLAY_MODE}")
    # Новое изменение: перерисовываем маркеры при смене режима
    draw_db_markers()
    
# --- Загружаем и обрезаем изображение для кнопок ---
try:
    image_path = "data//up_down_sm03.png"
    if not os.path.exists(image_path):
        print("Warning: 'up_down_sm02.png' not found. Using placeholder images.")
        original_image = create_placeholder_image(WINDOW_WIDTH, WINDOW_HEIGHT - LEVEL_HIGH)
    else:
        original_image = Image.open(image_path)
    
    button_width = original_image.width
    button_height = original_image.height // 4
    
    # Вырезаем верхнюю, среднюю и нижнюю части   

    up_button_image_pil = original_image.crop((0, 0, button_width, button_height))
    middle_button_image_pil = original_image.crop((0, button_height, button_width, button_height * 2))
    new_button_image_pil = original_image.crop((0, button_height * 2, button_width, button_height * 3))   
    down_button_image_pil = original_image.crop((0, button_height * 3, button_width, button_height * 4))
    

    up_button_photo = ImageTk.PhotoImage(up_button_image_pil)
    middle_button_photo = ImageTk.PhotoImage(middle_button_image_pil)
    down_button_photo = ImageTk.PhotoImage(down_button_image_pil)
    new_button_photo = ImageTk.PhotoImage(new_button_image_pil)    
    
    up_button_id = canvas.create_image(WINDOW_WIDTH // 2, LEVEL_HIGH + button_height // 2 + 1, image=up_button_photo)
    middle_button_id = canvas.create_image(WINDOW_WIDTH // 2, LEVEL_HIGH + button_height // 2 + button_height + 1, image=middle_button_photo)
    new_button_id = canvas.create_image(WINDOW_WIDTH // 2, LEVEL_HIGH + button_height // 2 + button_height * 2 + 1, image=new_button_photo)
    down_button_id = canvas.create_image(WINDOW_WIDTH // 2, LEVEL_HIGH + button_height // 2 + button_height * 3 + 1, image=down_button_photo)

    
    middle_text_id = canvas.create_text(WINDOW_WIDTH // 2, LEVEL_HIGH + button_height // 2 + button_height + 1, text=middle_text.get(), fill=config_vars['BUTTON_TEXT_COLOR'], font=("Arial", text_size))
    new_text_id = canvas.create_text(WINDOW_WIDTH // 2, LEVEL_HIGH + button_height // 2 + button_height * 2 + 1, text=new_text.get(), fill=config_vars['BUTTON_RMS_TEXT_COLOR'], font=("Arial", text_size))

except Exception as e:
    print(f"File or Image Loading Error: {e}")
    up_button_photo = None
    middle_button_photo = None
    down_button_photo = None
    up_button_id = None
    middle_button_id = None
    down_button_id = None
    middle_text_id = None

# --- Функции для перемещения окна ---
def start_move(event):
    window.x = event.x
    window.y = event.y

def stop_move(event):
    window.x = None
    window.y = None

def do_move(event):
    deltax = event.x - window.x
    deltay = event.y - window.y
    x = window.winfo_x() + deltax
    y = window.winfo_y() + deltay
    window.geometry(f"+{x}+{y}")

# --- Функции для кликов по кнопкам на Canvas ---
def check_button_click(event):
    if up_button_id:
        up_bbox = canvas.bbox(up_button_id)
        if up_bbox and up_bbox[0] <= event.x <= up_bbox[2] and up_bbox[1] <= event.y <= up_bbox[3]:
            increase_scale()
    
    if middle_button_id:
        middle_bbox = canvas.bbox(middle_button_id)
        if middle_bbox and middle_bbox[0] <= event.x <= middle_bbox[2] and middle_bbox[1] <= event.y <= middle_bbox[3]:
            reset_scale()
            
    # Проверка новой (четвёртой) кнопки
    if new_button_id:
        new_bbox = canvas.bbox(new_button_id)
        if new_bbox and new_bbox[0] <= event.x <= new_bbox[2] and new_bbox[1] <= event.y <= new_bbox[3]:
            # Здесь можно добавить вызов какой-нибудь новой функции,
            # например, для сброса RMS-пика
            switch_line()

    if down_button_id:
        down_bbox = canvas.bbox(down_button_id)
        if down_bbox and down_bbox[0] <= event.x <= down_bbox[2] and down_bbox[1] <= event.y <= down_bbox[3]:
            decrease_scale()
            

# Привязываем функции к событиям мыши
window.bind("<ButtonPress-1>", start_move)
window.bind("<ButtonRelease-1>", stop_move)
window.bind("<B1-Motion>", do_move)
canvas.bind("<Button-1>", check_button_click)

# --- Функция обновления уровня ---
def update_level():
    global log_level, peak_level, last_peak_time, last_button_press_time
    global db_peak_level, rms_peak_level, last_rms_peak_time
    global last_sample_time, last_print, rms_level, db_sc_level, min_line, db_rms_level, rms_log_peak
    try:
        level = meter_info.GetPeakValue()
        current_time = time.time()
        if current_time - last_print >= 1:
            print(f"SBLevel: {level:.3f} | db sc level: {db_sc_level:.2f} | Peak level: {peak_level:.2f} | dB peaklevel: {db_peak_level:.2f} | dB RMS Level {db_rms_level:.3f} | RMS Peak: {rms_peak_level:.2f} | rmslogpeak: {rms_log_peak:.3f}")
            last_print = time.time()

        
        sc_level = level * scale_factor
        sc_level = max(0.0, min(1.0, sc_level))
        
        db_sc_level = 20 * math.log10(max(min_line, sc_level))  #фикс <100 новое

        
        log_level = (db_sc_level - min_db) / (0 - min_db)
        log_level = max(0, min(1, log_level))
        
        rms_log_peak = (db_rms_level - min_db) / (0 - min_db)
        rms_log_peak = max(0, min(1, rms_log_peak))
        
        current_time = time.time()

        if DISPLAY_MODE == "linear":
            current_display_level = sc_level         
            rms_peak_level= rms_level
        else: # "logarithmic"
            current_display_level = log_level
            rms_peak_level= rms_log_peak


        bar_height = int(current_display_level * LEVEL_HIGH)
        canvas.coords(level_bar, 0, LEVEL_HIGH - bar_height, WINDOW_WIDTH, LEVEL_HIGH)
        
        # --- Логика "залипающего" пика (красная линия) --- КРАСНЫЙ ---
        
        if current_display_level >= peak_level:
            peak_level = current_display_level
            db_peak_level = db_sc_level
            last_peak_time = time.time()
        elif time.time() - last_peak_time > PEAK_DOWND:
            peak_level = max(peak_level - drop_rate, current_display_level)
            
            
        # Задаем координаты для "залипающего" пика --- КРАСНЫЙ ---
        
        peak_bar_y = int(LEVEL_HIGH - (peak_level * LEVEL_HIGH))
        canvas.coords(peak_bar, 0, peak_bar_y, WINDOW_WIDTH, peak_bar_y + 1)
        
        
# --- Симуляция RMS с использованием буфера --- ЖЁЛТЫЙ ---       

        if len(level_history) == level_history.maxlen:
            mean_square = sum(level_history) / len(level_history)
            rms_level = math.sqrt(mean_square)
        else:
            rms_level = min_line
            
        if current_time - last_sample_time >= SAMPLE_RATE_MS / 1000:
            level_history.append(sc_level ** 2)
            last_sample_time = current_time

# dB из линейного RMS
        db_rms_level = 20 * math.log10(rms_level) if rms_level > 0 else min_db


# залипание
#     if rms_level >= rms_peak_level:
#         rms_peak_level = rms_level
#         last_rms_peak_time = time.time()
#    elif time.time() - last_rms_peak_time > RMS_PEAK_DOWN:
#     rms_peak_level = rms_level

            
        # Задаем координаты для RMS пика --- ЖЁЛТЫЙ ---
        
        rms_peak_bar_y = int(LEVEL_HIGH - (rms_peak_level* LEVEL_HIGH))
        canvas.coords(rms_peak_bar, 0, rms_peak_bar_y, WINDOW_WIDTH, rms_peak_bar_y + 1)
        
        
        # Выводим текст на средней кнопке 
        
        if time.time() - last_button_press_time > 2:
            if db_peak_level >= min_db+1:
                if db_peak_level < -10:
                    middle_text.set(f"{db_peak_level:.0f}")
                else:
                    middle_text.set(f"{db_peak_level:.1f}")
            else:
                middle_text.set("--")
        
        if middle_text_id:
            canvas.itemconfigure(middle_text_id, text=middle_text.get())
            
        if new_text_id:       
        # Вывод на кнопке значения db_rms_level
            if db_rms_level < -10:
                new_text.set(f"{db_rms_level:.0f}")
            else:
                new_text.set(f"{db_rms_level:.1f}")
            if db_rms_level == 0 or db_rms_level <= min_db:
                new_text.set(f"--")
        if new_text_id:
            canvas.itemconfigure(new_text_id, text=new_text.get())

    except Exception as e:
        print(f"Get Level Error: {e}", end="\r")
        
    window.after(15, update_level)

# Новое изменение: начальная отрисовка маркеров
draw_db_markers()

# Запускаем цикл обновления
update_level()
window.mainloop()
