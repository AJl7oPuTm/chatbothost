import telebot
import time 
from datetime import datetime, timedelta
from bot_logic import random4ik
from bad_words import BAD_WORDS

TOKEN = '7842855646:AAENZtwsQnTN_L6laUOvpVID-4KSbCe0YS4'
bot = telebot.TeleBot(TOKEN)

user_warnings = {}
# Список ID администраторов
ADMIN_IDS = []  # Будет заполнен автоматически

# Кэш для хранения соответствия username -> user_id
username_cache = {}
# История мутов
mute_history = {}

@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, "Привет! Я Рыжий конопатый модерирую чат ")

@bot.message_handler(commands=['img_plz'])
def send_image(message):
    image_path = random4ik()
    
    if image_path == 'no_images':
        bot.reply_to(message, "Извините, изображения не найдены!")
    else:
        with open(image_path, 'rb') as photo:
            bot.send_photo(message.chat.id, photo)

def update_username_cache(username, user_id, user_name):
    """Обновить кэш username -> user_id"""
    if username:
        username_cache[username.lower()] = user_id
        print(f"DEBUG: Кэш обновлен: @{username} -> {user_id} ({user_name})")

def find_user_by_username(chat_id, username):
    """Найти пользователя по username в чате"""
    try:
        # Убираем @ если есть
        if username.startswith('@'):
            username = username[1:]
        
        # 1. Проверяем кэш
        if username.lower() in username_cache:
            user_id = username_cache[username.lower()]
            try:
                # Проверяем, что пользователь еще в чате
                chat_member = bot.get_chat_member(chat_id, user_id)
                return user_id, chat_member.user.username, chat_member.user.first_name
            except:
                # Пользователь вышел из чата, удаляем из кэша
                del username_cache[username.lower()]
        
        # 2. Ищем среди администраторов
        admins = bot.get_chat_administrators(chat_id)
        for admin in admins:
            if admin.user.username and admin.user.username.lower() == username.lower():
                update_username_cache(admin.user.username, admin.user.id, admin.user.first_name)
                return admin.user.id, admin.user.username, admin.user.first_name
        
        # 3. К сожалению, Bot API не позволяет получить обычного участника по username
        # Мы можем только сохранять информацию когда пользователь пишет
        
        return None, None, None
            
    except Exception as e:
        print(f"DEBUG: Ошибка поиска пользователя: {e}")
        return None, None, None

@bot.message_handler(commands=['addadmin'])
def add_admin(message):
    """Добавить администратора вручную"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Только существующие админы могут добавлять новых
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы могут использовать эту команду!")
        return
    
    admin_to_add = None
    admin_username = None
    admin_name = None
    
    # Способ 1: Ответ на сообщение
    if message.reply_to_message:
        admin_to_add = message.reply_to_message.from_user.id
        admin_username = message.reply_to_message.from_user.username
        admin_name = message.reply_to_message.from_user.first_name
        
        # Обновляем кэш
        update_username_cache(admin_username, admin_to_add, admin_name)
        
    else:
        # Способ 2: По ID или username
        command_parts = message.text.split()
        if len(command_parts) < 2:
            bot.reply_to(message, "❌ Использование:\n/addadmin [user_id или @username]\nили ответ на сообщение")
            return
        
        identifier = command_parts[1]
        
        # Если это @username
        if identifier.startswith('@'):
            username = identifier[1:]
            # Ищем в кэше или среди администраторов чата
            found_id, found_username, found_name = find_user_by_username(chat_id, username)
            
            if not found_id:
                bot.reply_to(message, f"❌ Пользователь {identifier} не найден. Возможные причины:\n"
                                      f"1. Пользователь не администратор чата\n"
                                      f"2. Бот не видел его сообщений\n"
                                      f"3. Username изменился\n\n"
                                      f"🔧 Решение:\n"
                                      f"• Ответьте на сообщение пользователя\n"
                                      f"• Используйте его user_id\n"
                                      f"• Попросите пользователя написать сообщение")
                return
            
            admin_to_add = found_id
            admin_username = found_username
            admin_name = found_name
        else:
            try:
                admin_to_add = int(identifier)
                # Пытаемся получить информацию о пользователе
                try:
                    chat_member = bot.get_chat_member(chat_id, admin_to_add)
                    admin_name = chat_member.user.first_name
                    admin_username = chat_member.user.username
                    update_username_cache(admin_username, admin_to_add, admin_name)
                except:
                    pass  # Если не получилось, продолжаем с ID
            except ValueError:
                bot.reply_to(message, "❌ Некорректный user_id")
                return
    
    # Добавляем в список администраторов
    if admin_to_add not in ADMIN_IDS:
        ADMIN_IDS.append(admin_to_add)
        
        # Формируем информацию о пользователе
        user_info = f"ID: {admin_to_add}"
        if admin_name:
            user_info = f"{admin_name} ({user_info})"
        if admin_username:
            user_info = f"@{admin_username} {user_info}"
        
        bot.reply_to(message, f"✅ Пользователь {user_info} добавлен в список администраторов бота!")
        print(f"DEBUG: Добавлен администратор {admin_to_add}")
    else:
        bot.reply_to(message, f"ℹ️ Пользователь уже в списке администраторов")

@bot.message_handler(commands=['deleteadmin'])
def delete_admin(message):
    """Удалить администратора из списка"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Только администраторы могут удалять
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы могут использовать эту команду!")
        return
    
    admin_to_remove = None
    admin_username = None
    admin_name = None
    
    # Способ 1: Ответ на сообщение
    if message.reply_to_message:
        admin_to_remove = message.reply_to_message.from_user.id
        admin_username = message.reply_to_message.from_user.username
        admin_name = message.reply_to_message.from_user.first_name
        
        # Обновляем кэш
        update_username_cache(admin_username, admin_to_remove, admin_name)
        
    else:
        # Способ 2: По ID или username
        command_parts = message.text.split()
        if len(command_parts) < 2:
            bot.reply_to(message, "❌ Использование:\n/deleteadmin [user_id или @username]\nили ответ на сообщение")
            return
        
        identifier = command_parts[1]
        
        # Если это @username
        if identifier.startswith('@'):
            username = identifier[1:]
            # Ищем в кэше или среди администраторов чата
            found_id, found_username, found_name = find_user_by_username(chat_id, username)
            
            if not found_id:
                bot.reply_to(message, f"❌ Пользователь {identifier} не найден.\n"
                                      f"🔧 Решение:\n"
                                      f"• Ответьте на сообщение пользователя\n"
                                      f"• Используйте его user_id")
                return
            
            admin_to_remove = found_id
            admin_username = found_username
            admin_name = found_name
        else:
            try:
                admin_to_remove = int(identifier)
                # Пытаемся получить информацию о пользователе
                try:
                    chat_member = bot.get_chat_member(chat_id, admin_to_remove)
                    admin_name = chat_member.user.first_name
                    admin_username = chat_member.user.username
                    update_username_cache(admin_username, admin_to_remove, admin_name)
                except:
                    pass  # Если не получилось, продолжаем с ID
            except ValueError:
                bot.reply_to(message, "❌ Некорректный user_id")
                return
    
    # Удаляем из списка администраторов
    if admin_to_remove in ADMIN_IDS:
        # Не позволяем удалить самого себя (чтобы не остаться без админов)
        if admin_to_remove == user_id:
            bot.reply_to(message, "⚠️ Вы не можете удалить сами себя из администраторов!")
            return
            
        ADMIN_IDS.remove(admin_to_remove)
        
        # Формируем информацию о пользователе
        user_info = f"ID: {admin_to_remove}"
        if admin_name:
            user_info = f"{admin_name} ({user_info})"
        if admin_username:
            user_info = f"@{admin_username} {user_info}"
        
        bot.reply_to(message, f"✅ Пользователь {user_info} удален из списка администраторов бота!")
        print(f"DEBUG: Удален администратор {admin_to_remove}")
    else:
        bot.reply_to(message, f"ℹ️ Пользователь не найден в списке администраторов")

@bot.message_handler(commands=['mute'])
def mute_user(message):
    """Замутить пользователя по @username, user_id или reply"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы!")
        return
    
    # Получаем цель
    target_user_id = None
    target_username = None
    target_name = None
    
    # Способ 1: Ответ на сообщение (самый надежный)
    if message.reply_to_message:
        target_user_id = message.reply_to_message.from_user.id
        target_username = message.reply_to_message.from_user.username
        target_name = message.reply_to_message.from_user.first_name
        
        # Обновляем кэш
        update_username_cache(target_username, target_user_id, target_name)
        
    # Способ 2: Указан username или ID
    else:
        command_parts = message.text.split()
        if len(command_parts) < 2:
            bot.reply_to(message, "❌ Использование:\n/mute @username [минуты] [причина]\n/mute user_id [минуты] [причина]\nили ответ на сообщение")
            return
        
        identifier = command_parts[1]
        
        # Если это @username
        if identifier.startswith('@'):
            # Ищем пользователя по username
            target_user_id, found_username, found_name = find_user_by_username(chat_id, identifier)
            
            if not target_user_id:
                bot.reply_to(message, f"❌ Не удалось найти пользователя {identifier}. Возможные причины:\n"
                                      f"1. Пользователь не администратор\n"
                                      f"2. Бот не видел его сообщений\n"
                                      f"3. Username изменился\n\n"
                                      f"🔧 Решение:\n"
                                      f"• Ответьте на сообщение пользователя\n"
                                      f"• Используйте его user_id\n"
                                      f"• Попросите пользователя написать сообщение")
                return
            
            target_username = found_username
            target_name = found_name
                
        # Если это user_id
        else:
            try:
                target_user_id = int(identifier)
                # Пытаемся получить информацию о пользователе
                try:
                    chat_member = bot.get_chat_member(chat_id, target_user_id)
                    target_name = chat_member.user.first_name
                    target_username = chat_member.user.username
                    # Обновляем кэш
                    update_username_cache(target_username, target_user_id, target_name)
                except:
                    pass  # Если не получилось, продолжаем с ID
            except ValueError:
                bot.reply_to(message, "❌ Некорректный ID. Используйте:\n• @username\n• user_id\n• Ответ на сообщение")
                return
    
    # Получаем время мута и причину
    minutes = 60  # По умолчанию 60 минут
    reason = "Нарушение правил чата"  # Причина по умолчанию
    
    command_parts = message.text.split()
    if len(command_parts) > 2:
        # Пробуем получить время мута
        try:
            minutes = int(command_parts[2])
            if minutes <= 0:
                minutes = 60
        except:
            # Если не число, значит это часть причины
            minutes = 60
    
    # Получаем причину (все что после времени)
    if len(command_parts) > 3:
        reason = " ".join(command_parts[3:])
    elif len(command_parts) == 3 and not command_parts[2].isdigit():
        # Если 3й аргумент не число, то это причина
        reason = command_parts[2]
        minutes = 60  # Время по умолчанию
    
    # Мутим
    try:
        until_date = datetime.now() + timedelta(minutes=minutes)
        
        permissions = telebot.types.ChatPermissions(
            can_send_messages=False,
            can_send_media_messages=False,
            can_send_polls=False,
            can_send_other_messages=False,
            can_add_web_page_previews=False,
            can_change_info=False,
            can_invite_users=False,
            can_pin_messages=False
        )
        
        print(f"DEBUG: Пытаюсь замутить пользователя {target_user_id} на {minutes} минут")
        
        bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=target_user_id,
            until_date=until_date,
            permissions=permissions
        )
        
        # Сохраняем историю мута
        mute_key = f"{chat_id}_{target_user_id}"
        mute_history[mute_key] = {
            'user_id': target_user_id,
            'admin_id': user_id,
            'admin_name': message.from_user.first_name,
            'mute_time': datetime.now(),
            'until_date': until_date,
            'reason': reason,
            'minutes': minutes
        }
        
        # Формируем информацию о пользователе
        user_info = ""
        if target_username:
            user_info += f"@{target_username} "
        if target_name:
            user_info += f"({target_name}) "
        user_info += f"[ID: {target_user_id}]"
        
        # Формируем время
        if minutes < 60:
            time_str = f"{minutes} минут"
        elif minutes < 1440:
            time_str = f"{minutes//60} часов"
        else:
            time_str = f"{minutes//1440} дней"
        
        # Формируем полное сообщение
        mute_message = f"✅ Пользователь {user_info} замучен на {time_str}!\n"
        mute_message += f"📝 Причина: {reason}\n"
        mute_message += f"👮 Администратор: {message.from_user.first_name}"
        
        bot.reply_to(message, mute_message)
        
    except Exception as e:
        error_msg = f"❌ Ошибка при муте: {str(e)}"
        print(f"DEBUG: {error_msg}")
        
        # Добавляем подсказку о правах
        if "not enough rights" in str(e).lower() or "rights" in str(e).lower():
            error_msg += "\n\n⚠️ У бота недостаточно прав! Нужно:\n"
            error_msg += "1. Сделать бота администратором группы\n"
            error_msg += "2. Дать права на ограничение участников"
            
        bot.reply_to(message, error_msg)

@bot.message_handler(commands=['mutereason'])
def show_mute_reason(message):
    """Показать причину мута пользователя"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы могут использовать эту команду!")
        return
    
    target_user_id = None
    target_username = None
    target_name = None
    
    # Способ 1: Ответ на сообщение
    if message.reply_to_message:
        target_user_id = message.reply_to_message.from_user.id
        target_username = message.reply_to_message.from_user.username
        target_name = message.reply_to_message.from_user.first_name
        
        # Обновляем кэш
        update_username_cache(target_username, target_user_id, target_name)
        
    else:
        # Способ 2: По username или ID
        command_parts = message.text.split()
        if len(command_parts) < 2:
            bot.reply_to(message, "❌ Использование:\n/mutereason @username\n/mutereason user_id\nили ответ на сообщение")
            return
        
        identifier = command_parts[1]
        
        # Если это @username
        if identifier.startswith('@'):
            # Ищем пользователя
            target_user_id, found_username, found_name = find_user_by_username(chat_id, identifier)
            
            if not target_user_id:
                bot.reply_to(message, f"❌ Не удалось найти пользователя {identifier}.\n"
                                      f"🔧 Решение:\n"
                                      f"• Ответьте на сообщение пользователя\n"
                                      f"• Используйте его user_id")
                return
            
            target_username = found_username
            target_name = found_name
        else:
            try:
                target_user_id = int(identifier)
                # Пытаемся получить информацию о пользователе
                try:
                    chat_member = bot.get_chat_member(chat_id, target_user_id)
                    target_name = chat_member.user.first_name
                    target_username = chat_member.user.username
                    update_username_cache(target_username, target_user_id, target_name)
                except:
                    pass  # Если не получилось, продолжаем с ID
            except ValueError:
                bot.reply_to(message, "❌ Некорректный user_id")
                return
    
    # Проверяем историю мута
    mute_key = f"{chat_id}_{target_user_id}"
    if mute_key in mute_history:
        mute_info = mute_history[mute_key]
        
        # Формируем информацию о пользователе
        user_info = ""
        if target_username:
            user_info += f"@{target_username} "
        if target_name:
            user_info += f"({target_name}) "
        user_info += f"[ID: {target_user_id}]"
        
        # Формируем время
        minutes = mute_info['minutes']
        if minutes < 60:
            time_str = f"{minutes} минут"
        elif minutes < 1440:
            time_str = f"{minutes//60} часов"
        else:
            time_str = f"{minutes//1440} дней"
        
        mute_message = f"🔍 Информация о муте пользователя {user_info}:\n"
        mute_message += f"📝 Причина: {mute_info['reason']}\n"
        mute_message += f"⏱️ Время мута: {time_str}\n"
        mute_message += f"👮 Администратор: {mute_info['admin_name']} (ID: {mute_info['admin_id']})\n"
        mute_message += f"🕐 Время мута: {mute_info['mute_time'].strftime('%Y-%m-%d %H:%M:%S')}\n"
        mute_message += f"🕐 До: {mute_info['until_date'].strftime('%Y-%m-%d %H:%M:%S')}"
        
        bot.reply_to(message, mute_message)
    else:
        # Формируем информацию о пользователе
        user_info = ""
        if target_username:
            user_info += f"@{target_username} "
        if target_name:
            user_info += f"({target_name}) "
        user_info += f"[ID: {target_user_id}]"
        
        bot.reply_to(message, f"ℹ️ Пользователь {user_info} не имеет активного мута или информация о муте не сохранилась.")

@bot.message_handler(commands=['unmute'])
def unmute_user(message):
    """Размутить пользователя по @username, user_id или reply"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Проверяем права
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы могут использовать эту команду!")
        return
    
    # Получаем цель для размута
    target_user_id = None
    target_username = None
    target_name = None
    
    # Способ 1: Ответ на сообщение (самый надежный)
    if message.reply_to_message:
        target_user_id = message.reply_to_message.from_user.id
        target_username = message.reply_to_message.from_user.username
        target_name = message.reply_to_message.from_user.first_name
        
        # Обновляем кэш
        update_username_cache(target_username, target_user_id, target_name)
        
    # Способ 2: Указан username или ID
    else:
        command_parts = message.text.split()
        if len(command_parts) < 2:
            bot.reply_to(message, "❌ Использование:\n/unmute @username\n/unmute user_id\nили ответ на сообщение")
            return
        
        identifier = command_parts[1]
        
        # Если указан username с @
        if identifier.startswith('@'):
            # Ищем пользователя по username
            target_user_id, found_username, found_name = find_user_by_username(chat_id, identifier)
            
            if not target_user_id:
                bot.reply_to(message, f"❌ Не удалось найти пользователя {identifier}.\n"
                                      f"🔧 Решение:\n"
                                      f"• Ответьте на сообщение пользователя\n"
                                      f"• Используйте его user_id")
                return
            
            target_username = found_username
            target_name = found_name
        
        # Способ 3: Указан user_id (число)
        else:
            try:
                target_user_id = int(identifier)
                # Пытаемся получить информацию о пользователе
                try:
                    chat_member = bot.get_chat_member(chat_id, target_user_id)
                    target_name = chat_member.user.first_name
                    target_username = chat_member.user.username
                    # Обновляем кэш
                    update_username_cache(target_username, target_user_id, target_name)
                except:
                    pass  # Если не получилось, продолжаем с ID
            except ValueError:
                bot.reply_to(message, f"❌ Некорректный идентификатор. Используйте:\n• @username\n• user_id\n• Ответ на сообщение")
                return
    
    # Размучиваем
    try:
        print(f"DEBUG: Размут пользователя {target_user_id}")
        
        permissions = telebot.types.ChatPermissions(
            can_send_messages=True,
            can_send_media_messages=True,
            can_send_polls=True,
            can_send_other_messages=True,
            can_add_web_page_previews=True,
            can_change_info=True,
            can_invite_users=True,
            can_pin_messages=True
        )
        
        bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=target_user_id,
            permissions=permissions
        )
        
        # Удаляем из истории мута
        mute_key = f"{chat_id}_{target_user_id}"
        if mute_key in mute_history:
            del mute_history[mute_key]
        
        # Формируем информацию о пользователе
        user_info = ""
        if target_username:
            user_info += f"@{target_username} "
        if target_name:
            user_info += f"({target_name}) "
        user_info += f"[ID: {target_user_id}]"
        
        success_msg = f"✅ Пользователь {user_info} размучен!"
        
        bot.reply_to(message, success_msg)
        
        # Сбрасываем предупреждения
        if target_user_id in user_warnings:
            del user_warnings[target_user_id]
            print(f"DEBUG: Сброшены предупреждения для {target_user_id}")
            
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка при размуте: {str(e)}")

@bot.message_handler(commands=['id'])
def get_user_id(message):
    """Получить user_id по @username или reply"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы могут использовать эту команду!")
        return
    
    target_user_id = None
    target_username = None
    target_name = None
    
    # Способ 1: Ответ на сообщение (лучший способ)
    if message.reply_to_message:
        target_user_id = message.reply_to_message.from_user.id
        target_username = message.reply_to_message.from_user.username
        target_name = message.reply_to_message.from_user.first_name
        
        # Обновляем кэш
        update_username_cache(target_username, target_user_id, target_name)
        
        reply_msg = f"👤 {target_name}\n"
        if target_username:
            reply_msg += f"📛 @{target_username}\n"
        reply_msg += f"🆔 `{target_user_id}`"
        
        bot.reply_to(message, reply_msg, parse_mode='Markdown')
        return
    
    # Способ 2: Указан @username
    command_parts = message.text.split()
    if len(command_parts) < 2:
        bot.reply_to(message, "❌ Использование:\n/id @username\nили ответьте на сообщение пользователя")
        return
    
    username = command_parts[1]
    if not username.startswith('@'):
        bot.reply_to(message, "❌ Укажите @username (например: /id @username)")
        return
    
    # Ищем пользователя
    bot.reply_to(message, f"🔍 Поиск {username}...")
    
    target_user_id, found_username, found_name = find_user_by_username(chat_id, username)
    
    if not target_user_id:
        bot.reply_to(message, f"❌ Не удалось найти {username}.\n"
                              f"📝 Примечание: Бот может найти пользователя по @username только если:\n"
                              f"1. Пользователь администратор\n"
                              f"2. Бот ранее видел его сообщения (и запомнил в кэш)\n\n"
                              f"🔧 Решение:\n"
                              f"• Ответьте на сообщение пользователя командой /id\n"
                              f"• Попросите пользователя написать сообщение\n"
                              f"• Используйте user_id вместо username")
        return
    
    # Получаем статус пользователя
    try:
        chat_member = bot.get_chat_member(chat_id, target_user_id)
        status = "Участник"
        if chat_member.status == 'administrator':
            status = "Администратор"
        elif chat_member.status == 'creator':
            status = "Создатель"
        elif chat_member.status == 'restricted':
            status = "Ограничен"
        elif chat_member.status == 'left':
            status = "Вышел из чата"
        elif chat_member.status == 'kicked':
            status = "Забанен"
    except:
        status = "Неизвестно"
    
    reply_msg = f"👤 {found_name}\n"
    if found_username:
        reply_msg += f"📛 @{found_username}\n"
    reply_msg += f"🆔 `{target_user_id}`\n"
    reply_msg += f"📊 Статус: {status}"
    
    bot.reply_to(message, reply_msg, parse_mode='Markdown')

@bot.message_handler(commands=['user_warnings'])
def check_user_warnings(message):
    """Проверить предупреждения конкретного пользователя"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы могут использовать эту команду!")
        return
    
    target_user_id = None
    target_username = None
    target_name = None
    
    # Способ 1: Ответ на сообщение
    if message.reply_to_message:
        target_user_id = message.reply_to_message.from_user.id
        target_username = message.reply_to_message.from_user.username
        target_name = message.reply_to_message.from_user.first_name
        
        # Обновляем кэш
        update_username_cache(target_username, target_user_id, target_name)
        
    else:
        # Способ 2: По username или ID
        command_parts = message.text.split()
        if len(command_parts) < 2:
            bot.reply_to(message, "❌ Использование:\n/user_warnings @username\n/user_warnings user_id\nили ответ на сообщение")
            return
        
        identifier = command_parts[1]
        
        # Если это @username
        if identifier.startswith('@'):
            # Ищем пользователя
            target_user_id, found_username, found_name = find_user_by_username(chat_id, identifier)
            
            if not target_user_id:
                bot.reply_to(message, f"❌ Не удалось найти пользователя {identifier}.\n"
                                      f"🔧 Решение:\n"
                                      f"• Ответьте на сообщение пользователя\n"
                                      f"• Используйте его user_id")
                return
            
            target_username = found_username
            target_name = found_name
        else:
            try:
                target_user_id = int(identifier)
                # Пытаемся получить информацию о пользователе
                try:
                    chat_member = bot.get_chat_member(chat_id, target_user_id)
                    target_name = chat_member.user.first_name
                    target_username = chat_member.user.username
                    update_username_cache(target_username, target_user_id, target_name)
                except:
                    pass  # Если не получилось, продолжаем с ID
            except ValueError:
                bot.reply_to(message, "❌ Некорректный user_id")
                return
    
    # Проверяем предупреждения
    if target_user_id in user_warnings:
        warnings_count = user_warnings[target_user_id]
        warnings_left = 3 - warnings_count
        
        # Формируем информацию о пользователе
        user_info = ""
        if target_username:
            user_info += f"@{target_username} "
        if target_name:
            user_info += f"({target_name}) "
        user_info += f"[ID: {target_user_id}]"
        
        warning_msg = f"📊 Предупреждения пользователя {user_info}:\n"
        warning_msg += f"⚠️ Количество: {warnings_count}/3\n"
        warning_msg += f"🎯 Осталось попыток: {warnings_left}\n"
        
        if warnings_count >= 2:
            warning_msg += "🔴 Внимание! Следующее нарушение = мут на 7 дней!"
        elif warnings_count == 1:
            warning_msg += "🟡 Предупреждение! Будьте осторожны!"
        else:
            warning_msg += "🟢 Нарушений нет"
        
        bot.reply_to(message, warning_msg)
    else:
        # Формируем информацию о пользователе
        user_info = ""
        if target_username:
            user_info += f"@{target_username} "
        if target_name:
            user_info += f"({target_name}) "
        user_info += f"[ID: {target_user_id}]"
        
        bot.reply_to(message, f"✅ У пользователя {user_info} нет предупреждений")

@bot.message_handler(commands=['admins'])
def show_admins(message):
    """Показать список администраторов бота"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы!")
        return
    
    if ADMIN_IDS:
        admins_list = []
        for admin_id in ADMIN_IDS:
            try:
                # Пытаемся получить имя администратора
                chat_member = bot.get_chat_member(chat_id, admin_id)
                name = chat_member.user.first_name
                username = f" @{chat_member.user.username}" if chat_member.user.username else ""
                # Определяем, это текущий пользователь или нет
                is_you = " (вы)" if admin_id == user_id else ""
                admins_list.append(f"• {name}{username} (ID: {admin_id}){is_you}")
            except:
                is_you = " (вы)" if admin_id == user_id else ""
                admins_list.append(f"• ID: {admin_id}{is_you}")
        
        admins_text = "\n".join(admins_list)
        bot.reply_to(message, f"👑 Список администраторов бота ({len(ADMIN_IDS)}):\n{admins_text}")
    else:
        bot.reply_to(message, "📭 Список администраторов бота пуст")

@bot.message_handler(commands=['cache'])
def show_cache(message):
    """Показать кэш username"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы!")
        return
    
    if username_cache:
        cache_list = []
        for username, uid in username_cache.items():
            # Проверяем, что пользователь еще в чате
            try:
                chat_member = bot.get_chat_member(chat_id, uid)
                status = "✅ В чате"
            except:
                status = "❌ Не в чате"
            
            cache_list.append(f"• @{username}: {uid} {status}")
        
        cache_text = "\n".join(cache_list)
        bot.reply_to(message, f"📦 Кэш username ({len(username_cache)} записей):\n{cache_text}")
    else:
        bot.reply_to(message, "📭 Кэш пуст")

@bot.message_handler(commands=['clear_cache'])
def clear_cache(message):
    """Очистить кэш"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if user_id not in ADMIN_IDS:
        bot.reply_to(message, "❌ Только администраторы!")
        return
    
    count = len(username_cache)
    username_cache.clear()
    bot.reply_to(message, f"✅ Кэш очищен! Удалено {count} записей.")

@bot.message_handler(commands=['my_id'])
def show_my_id(message):
    """Показать свой user_id"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    
    # Обновляем кэш
    update_username_cache(username, user_id, first_name)
    
    reply_msg = f"👤 {first_name}\n"
    if username:
        reply_msg += f"📛 @{username}\n"
    reply_msg += f"🆔 `{user_id}`\n"
    reply_msg += f"👑 Администратор бота: {'✅ Да' if user_id in ADMIN_IDS else '❌ Нет'}"
    
    bot.reply_to(message, reply_msg, parse_mode='Markdown')

@bot.message_handler(commands=['check_me'])
def check_me(message):
    """Проверить свой статус"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Обновляем кэш
    update_username_cache(message.from_user.username, user_id, message.from_user.first_name)
    
    try:
        chat_member = bot.get_chat_member(chat_id, user_id)
        
        status_emoji = {
            'creator': '👑',
            'administrator': '⭐',
            'member': '👤',
            'restricted': '⏸️',
            'left': '🚪',
            'kicked': '🚫'
        }
        
        emoji = status_emoji.get(chat_member.status, '❓')
        
        status_msg = f"{emoji} Статус в чате: **{chat_member.status}**\n"
        status_msg += f"🆔 Ваш ID: `{user_id}`\n"
        status_msg += f"👑 Администратор бота: {'✅ Да' if user_id in ADMIN_IDS else '❌ Нет'}\n"
        status_msg += f"📛 Username: @{message.from_user.username}" if message.from_user.username else "📛 Username: не установлен"
        
        bot.reply_to(message, status_msg, parse_mode='Markdown')
        
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {str(e)}\nВаш ID: `{user_id}`", parse_mode='Markdown')

@bot.message_handler(commands=['warnings'])
def check_warnings(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Обновляем кэш
    update_username_cache(message.from_user.username, user_id, message.from_user.first_name)
    
    # Администраторы видят все предупреждения
    if user_id in ADMIN_IDS:
        if user_warnings:
            warnings_list = []
            for uid, count in user_warnings.items():
                try:
                    # Пытаемся получить имя пользователя
                    user_info = bot.get_chat_member(chat_id, uid)
                    name = user_info.user.first_name
                    username = f" @{user_info.user.username}" if user_info.user.username else ""
                    warnings_left = 3 - count
                    status = f"({count}/3, осталось: {warnings_left})"
                    warnings_list.append(f"• {name}{username} (ID: {uid}): {status}")
                except:
                    warnings_left = 3 - count
                    status = f"({count}/3, осталось: {warnings_left})"
                    warnings_list.append(f"• ID: {uid}: {status}")
            
            warnings_text = "\n".join(warnings_list)
            bot.reply_to(message, f"📊 Все предупреждения в чате:\n{warnings_text}")
        else:
            bot.reply_to(message, "✅ Нет активных предупреждений")
    else:
        # Обычные пользователи видят только свои
        if user_id in user_warnings:
            warnings_left = 3 - user_warnings[user_id]
            bot.reply_to(message, f"⚠️ У вас {user_warnings[user_id]}/3 предупреждений\n🎯 Осталось попыток: {warnings_left}")
        else:
            bot.reply_to(message, "✅ У вас нет предупреждений")

@bot.message_handler(commands=['help'])
def show_help(message):
    help_text = """
🤖 <b>Рыжий конопатый - команды:</b>

👤 <b>Основные:</b>
/start - Начать работу
/img_plz - Случайный котик
/my_id - Показать ваш ID
/check_me - Проверить статус

👑 <b>Управление администраторами:</b>
/addadmin @username - Добавить администратора*
/addadmin user_id - Добавить по ID
/deleteadmin @username - Удалить администратора*
/deleteadmin user_id - Удалить по ID
/admins - Список администраторов бота

⚙️ <b>Модерация:</b>
/mute @username [минуты] [причина] - Замутить с причиной
/mute user_id [минуты] [причина] - Замутить по ID с причиной
/unmute @username - Размутить
/unmute user_id - Размутить по ID
/mutereason @username - Показать причину мута
/id @username - Узнать ID пользователя*
/warnings - Показать все предупреждения
/user_warnings @username - Предупреждения пользователя*

🔧 <b>Технические:</b>
/cache - Показать кэш username
/clear_cache - Очистить кэш

💬 <b>Примеры использования mute:</b>
• /mute @username 60 нарушение правил
• /mute @username нарушение правил (60 минут по умолчанию)
• /mute 123456789 120 спам
• Ответ на сообщение с командой /mute 30 флуд

⚠️ <i>Поиск по @username работает только если:</i>
1. Пользователь администратор чата
2. Бот видел его сообщения (сохранено в кэш)

📝 <b>Правила:</b>
• Нецензурная речь = предупреждение
• 3 предупреждения = мут на 7 дней
• Сообщения с матом удаляются
    """
    bot.reply_to(message, help_text, parse_mode='HTML')

@bot.message_handler(content_types=['text'])
def check_bad_words(message):
    # Пропускаем команды
    if message.text.startswith('/'):
        return
    
    user_id = message.from_user.id
    chat_id = message.chat.id
    user_name = message.from_user.first_name
    username = message.from_user.username
    
    # Обновляем кэш при каждом сообщении
    update_username_cache(username, user_id, user_name)
    
    # Администраторы не получают предупреждения
    if user_id in ADMIN_IDS:
        return
    
    # Проверяем сообщение
    message_text_lower = message.text.lower()
    
    found_bad_words = []
    for bad_word in BAD_WORDS:
        if bad_word in message_text_lower:
            found_bad_words.append(bad_word)
    
    if found_bad_words:
        # Сначала удаляем сообщение (даже если это 3-е предупреждение)
        try:
            bot.delete_message(chat_id, message.message_id)
            print(f"DEBUG: Сообщение удалено для пользователя {user_id}")
        except Exception as e:
            print(f"Не удалось удалить сообщение: {e}")
        
        # Увеличиваем счетчик предупреждений
        if user_id not in user_warnings:
            user_warnings[user_id] = 0
        
        user_warnings[user_id] += 1
        
        print(f"DEBUG: Предупреждение {user_warnings[user_id]}/3 для пользователя {user_id}")
        
        if user_warnings[user_id] >= 3:
            # Мут на 7 дней
            try:
                until_date = datetime.now() + timedelta(days=7)
                
                permissions = telebot.types.ChatPermissions(
                    can_send_messages=False,
                    can_send_media_messages=False,
                    can_send_polls=False,
                    can_send_other_messages=False,
                    can_add_web_page_previews=False,
                    can_change_info=False,
                    can_invite_users=False,
                    can_pin_messages=False
                )
                
                print(f"DEBUG: Пытаюсь автоматически замутить {user_id} на 7 дней")
                
                bot.restrict_chat_member(
                    chat_id=chat_id,
                    user_id=user_id,
                    until_date=until_date,
                    permissions=permissions
                )
                
                mute_msg = f"🚫 {user_name} получил мут на 7 дней! (3/3 предупреждений)\n"
                mute_msg += f"📝 Причина: нецензурная речь"
                
                # Сохраняем историю мута за мат
                mute_key = f"{chat_id}_{user_id}"
                mute_history[mute_key] = {
                    'user_id': user_id,
                    'admin_id': 0,  # 0 = система
                    'admin_name': "Система",
                    'mute_time': datetime.now(),
                    'until_date': until_date,
                    'reason': "Нецензурная речь (3 предупреждения)",
                    'minutes': 10080  # 7 дней в минутах
                }
                
                bot.send_message(chat_id, mute_msg)
                
                # Сбрасываем предупреждения ПОСЛЕ успешного мута
                if user_id in user_warnings:
                    del user_warnings[user_id]
                    print(f"DEBUG: Предупреждения сброшены для пользователя {user_id}")
                    
            except Exception as e:
                print(f"DEBUG: Ошибка мута: {str(e)}")
                error_msg = f"⚠️ Ошибка при муте пользователя {user_name}!"
                
                # Добавляем подсказку о правах
                if "not enough rights" in str(e).lower() or "rights" in str(e).lower():
                    error_msg += "\n\n❌ У бота недостаточно прав! Нужно:\n"
                    error_msg += "1. Сделать бота администратором группы\n"
                    error_msg += "2. Дать права на ограничение участников"
                    
                bot.send_message(chat_id, error_msg)
        else:
            # Предупреждение
            warnings_left = 3 - user_warnings[user_id]
            warning_msg = f"⚠️ {user_name}, нецензурная речь запрещена!\n"
            warning_msg += f"📊 Предупреждение {user_warnings[user_id]}/3\n"
            warning_msg += f"🎯 Осталось попыток: {warnings_left}"
            
            bot.send_message(chat_id, warning_msg)

# Запуск бота
if __name__ == "__main__":
    print("=" * 50)
    print("🤖 Рыжий конопатый запущен!")
    print(f"📝 Загружено {len(BAD_WORDS)} плохих слов")
    print("=" * 50)
    print("👑 Команды модерации:")
    print("/mute @username 60 причина - замутить с причиной")
    print("/mutereason @username - показать причину мута")
    print("=" * 50)
    print("⚠️  ВАЖНО: Для работы мутов бот должен быть:")
    print("1. Администратором группы")
    print("2. Иметь права: 'Блокировка участников'")
    print("=" * 50)
    print("⚠️  Поиск по @username работает если:")
    print("1. Пользователь администратор чата ИЛИ")
    print("2. Бот видел его сообщения (сохранено в кэш)")
    print("=" * 50)
    
    # Автоматически добавляем владельца при запуске
    YOUR_USER_ID = 1087968824  # ← ЗАМЕНИТЕ НА ВАШ ID!
    ADMIN_IDS.append(YOUR_USER_ID)
    print(f"✅ Ваш ID {YOUR_USER_ID} добавлен в администраторы")
    
    try:
        bot.infinity_polling(timeout=60, long_polling_timeout=30)
    except Exception as e:
        print(f"❌ Ошибка: {e}")