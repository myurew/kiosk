#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Попутчик Bot - Carpooling Bot for Asino-Tomsk routes
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional
import re

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ConversationHandler,
    MessageHandler,
    filters,
    ContextTypes
)

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# States for conversation
(
    CHOOSING_DIRECTION, 
    WAITING_DATE, 
    WAITING_TIME, 
    WAITING_PHONE,
    DRIVER_CHOOSING_ACTION
) = range(5)

# Data storage (in production, use a database)
trips: Dict[int, Dict] = {}
drivers: Dict[int, Dict] = {}
passengers: Dict[int, Dict] = {}
active_responds: Dict[int, Dict] = {}  # trip_id -> {passenger_id, driver_id}

class Trip:
    def __init__(self, trip_id: int, user_id: int, direction: str, date: str, time: str, phone: str, user_type: str):
        self.trip_id = trip_id
        self.user_id = user_id
        self.direction = direction  # 'Асино - Томск' or 'Томск - Асино'
        self.date = date
        self.time = time
        self.phone = phone
        self.user_type = user_type  # 'passenger' or 'driver'
        self.status = 'active'  # 'active', 'booked', 'completed', 'cancelled'

class Driver:
    def __init__(self, user_id: int, name: str, car: str, phone: str):
        self.user_id = user_id
        self.name = name
        self.car = car
        self.phone = phone

class Passenger:
    def __init__(self, user_id: int, name: str, phone: str):
        self.user_id = user_id
        self.name = name
        self.phone = phone

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler"""
    user = update.effective_user
    keyboard = [
        [InlineKeyboardButton("Создать поездку как пассажир", callback_data='create_passenger_trip')],
        [InlineKeyboardButton("Создать поездку как водитель", callback_data='create_driver_trip')],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"Привет, {user.first_name}! 👋\n\n"
        "Добро пожаловать в бота Попутчик! 🚗\n\n"
        "Я помогу вам найти попутчиков или водителей по маршрутам:\n"
        "• Асино - Томск\n"
        "• Томск - Асино\n\n"
        "Выберите, как вы хотите использовать бота:",
        reply_markup=reply_markup
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline button presses"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == 'create_passenger_trip':
        await query.edit_message_text("Вы создаете поездку как пассажир.")
        return await choose_direction(update, context, 'passenger')
    
    elif data == 'create_driver_trip':
        await query.edit_message_text("Вы регистрируетесь как водитель.\n\nВведите ваше имя:")
        context.user_data['registering_as_driver'] = True
        return WAITING_DATE  # Reuse state for getting driver info
    
    elif data.startswith('direction_'):
        direction = data.split('_')[1]
        context.user_data['direction'] = direction
        await query.edit_message_text(f"Вы выбрали направление: {direction}\n\nТеперь введите дату поездки в формате ДД.ММ.ГГГГ:")
        return WAITING_DATE
    
    elif data.startswith('trip_card_'):
        trip_id = int(data.split('_')[2])
        if trip_id in trips:
            trip = trips[trip_id]
            keyboard = [
                [InlineKeyboardButton("Написать", callback_data=f'message_passenger_{trip.user_id}')],
                [InlineKeyboardButton("Откликнуться", callback_data=f'respond_trip_{trip_id}')],
                [InlineKeyboardButton("Назад", callback_data='back_to_trips')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            message = f"📋 Карточка поездки №{trip.trip_id}\n\n"
            message += f"Маршрут: {trip.direction}\n"
            message += f"Дата: {trip.date}\n"
            message += f"Время: {trip.time}\n"
            message += f"Телефон для связи: {trip.phone}\n\n"
            
            await query.edit_message_text(message, reply_markup=reply_markup)
        return DRIVER_CHOOSING_ACTION
    
    elif data.startswith('respond_trip_'):
        trip_id = int(data.split('_')[2])
        if trip_id in trips:
            trip = trips[trip_id]
            # Save the trip ID for later use
            context.user_data['responding_to_trip'] = trip_id
            
            # Ask driver for their info
            await query.edit_message_text(
                "Пожалуйста, предоставьте информацию о себе (водителе):\n\n"
                "Введите ваше имя:"
            )
            return WAITING_DATE  # Reuse state for getting driver info
    
    elif data.startswith('accept_driver_'):
        driver_id = int(data.split('_')[2])
        passenger_id = int(data.split('_')[3])
        
        # Find the trip associated with this respond
        trip_id = None
        for t_id, respond in active_responds.items():
            if respond['passenger_id'] == passenger_id and respond['driver_id'] == driver_id:
                trip_id = t_id
                break
        
        if trip_id and trip_id in trips:
            trip = trips[trip_id]
            if driver_id in drivers:
                driver = drivers[driver_id]
                
                # Send confirmation to passenger
                message = f"🎉 Поездка подтверждена!\n\n"
                message += f"Маршрут: {trip.direction}\n"
                message += f"Дата: {trip.date}\n"
                message += f"Время: {trip.time}\n"
                message += f"Водитель: {driver.name}\n"
                message += f"Автомобиль: {driver.car}\n"
                message += f"Телефон водителя: {driver.phone}\n\n"
                message += "Удачной поездки! 🚗"
                
                try:
                    await context.bot.send_message(chat_id=passenger_id, text=message)
                    await query.edit_message_text("Вы приняли поездку! Водитель уведомлен.")
                    
                    # Send confirmation to driver
                    driver_message = f"🚗 Пассажир принял вашу поездку!\n\n"
                    driver_message += f"Маршрут: {trip.direction}\n"
                    driver_message += f"Дата: {trip.date}\n"
                    driver_message += f"Время: {trip.time}\n"
                    # Get passenger info if available
                    if passenger_id in passengers:
                        passenger = passengers[passenger_id]
                        driver_message += f"Пассажир: {passenger.name}\n"
                        driver_message += f"Телефон пассажира: {passenger.phone}\n\n"
                    
                    await context.bot.send_message(chat_id=driver_id, text=driver_message)
                    
                    # Update trip status
                    trip.status = 'booked'
                except Exception as e:
                    logger.error(f"Error sending message to passenger: {e}")
    
    elif data.startswith('decline_driver_'):
        driver_id = int(data.split('_')[2])
        passenger_id = int(data.split('_')[3])
        
        await context.bot.send_message(
            chat_id=passenger_id,
            text="Вы отклонили поездку. Водитель уведомлен."
        )
        # Send message to driver too
        await context.bot.send_message(
            chat_id=driver_id,
            text="Пассажир отклонил вашу поездку."
        )
        await query.edit_message_text("Вы отклонили поездку.")
    
    elif data.startswith('message_passenger_'):
        # This handles when a driver clicks "Написать" on a passenger's trip
        passenger_id = int(data.split('_')[2])
        driver_id = query.from_user.id
        
        # Create a direct chat between driver and passenger
        try:
            # Send message to passenger
            await context.bot.send_message(
                chat_id=passenger_id,
                text=f"Водитель @{query.from_user.username or query.from_user.first_name} хочет с вами связаться. Начните диалог."
            )
            # Send message to driver
            await context.bot.send_message(
                chat_id=driver_id,
                text=f"Сообщение отправлено пассажиру. Можете написать ему напрямую."
            )
        except Exception as e:
            logger.error(f"Error sending message to users: {e}")
            await query.edit_message_text("Ошибка при отправке сообщения.")
    
    elif data.startswith('message_driver_'):
        # This handles when a passenger clicks "Написать" on a driver's response
        driver_id = int(data.split('_')[2])
        passenger_id = query.from_user.id
        
        # Create a direct chat between passenger and driver
        try:
            # Send message to driver
            await context.bot.send_message(
                chat_id=driver_id,
                text=f"Пассажир @{query.from_user.username or query.from_user.first_name} хочет с вами связаться. Начните диалог."
            )
            # Send message to passenger
            await context.bot.send_message(
                chat_id=passenger_id,
                text=f"Сообщение отправлено водителю. Можете написать ему напрямую."
            )
        except Exception as e:
            logger.error(f"Error sending message to users: {e}")
            await query.edit_message_text("Ошибка при отправке сообщения.")
    
    elif data == 'back_to_trips':
        # Show available trips again
        await show_available_trips(query, context)
    
    return ConversationHandler.END

async def choose_direction(update: Update, context: ContextTypes.DEFAULT_TYPE, user_type: str):
    """Ask user to choose direction"""
    context.user_data['user_type'] = user_type
    
    keyboard = [
        [InlineKeyboardButton("Асино - Томск", callback_data='direction_Асино - Томск')],
        [InlineKeyboardButton("Томск - Асино", callback_data='direction_Томск - Асино')],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.callback_query.edit_message_text(
        "Выберите направление поездки:",
        reply_markup=reply_markup
    )
    return CHOOSING_DIRECTION

async def get_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get date from user"""
    if 'direction' in context.user_data:
        date_text = update.message.text
        # Simple validation for date format DD.MM.YYYY
        if re.match(r'\d{2}\.\d{2}\.\d{4}', date_text):
            context.user_data['date'] = date_text
            await update.message.reply_text(f"Дата: {date_text}\n\nТеперь введите время в формате ЧЧ:ММ:")
            return WAITING_TIME
        else:
            await update.message.reply_text("Неверный формат даты. Пожалуйста, введите дату в формате ДД.ММ.ГГГГ:")
            return WAITING_DATE
    elif context.user_data.get('registering_as_driver'):
        # This is for driver registration
        context.user_data['driver_name'] = update.message.text
        await update.message.reply_text("Введите марку и модель вашего автомобиля:")
        return WAITING_TIME
    else:
        # This is for driver info collection when responding to a trip
        context.user_data['driver_name'] = update.message.text
        await update.message.reply_text("Введите марку и модель вашего автомобиля:")
        return WAITING_TIME

async def get_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get time from user"""
    if 'date' in context.user_data:
        time_text = update.message.text
        # Simple validation for time format HH:MM
        if re.match(r'\d{2}:\d{2}', time_text):
            context.user_data['time'] = time_text
            await update.message.reply_text("Введите ваш телефон для связи:")
            return WAITING_PHONE
        else:
            await update.message.reply_text("Неверный формат времени. Пожалуйста, введите время в формате ЧЧ:ММ:")
            return WAITING_TIME
    elif context.user_data.get('registering_as_driver'):
        # This is for driver registration
        context.user_data['driver_car'] = update.message.text
        await update.message.reply_text("Введите ваш телефон для связи:")
        return WAITING_PHONE
    else:
        # This is for driver info collection when responding to a trip
        context.user_data['driver_car'] = update.message.text
        await update.message.reply_text("Введите ваш телефон для связи:")
        return WAITING_PHONE

async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get phone from user and create trip or register driver"""
    user = update.effective_user
    phone = update.message.text

    if context.user_data.get('registering_as_driver'):
        # Register the driver
        driver_name = context.user_data.get('driver_name', user.first_name)
        driver_car = context.user_data.get('driver_car', 'Не указан')
        
        # Create driver record
        driver = Driver(user.id, driver_name, driver_car, phone)
        drivers[user.id] = driver
        
        await update.message.reply_text(
            f"✅ Вы зарегистрированы как водитель!\n\n"
            f"Имя: {driver.name}\n"
            f"Автомобиль: {driver.car}\n"
            f"Телефон: {driver.phone}\n\n"
            f"Теперь вы будете получать уведомления о поездках от пассажиров."
        )
        
        # Clear user data
        context.user_data.clear()
        return ConversationHandler.END

    user_type = context.user_data.get('user_type')
    
    if user_type == 'passenger':
        # Create passenger trip
        direction = context.user_data['direction']
        date = context.user_data['date']
        time = context.user_data['time']
        
        # Generate trip ID
        trip_id = len(trips) + 1
        while trip_id in trips:
            trip_id += 1
        
        trip = Trip(trip_id, user.id, direction, date, time, phone, 'passenger')
        trips[trip_id] = trip
        
        # Create passenger record
        passenger = Passenger(user.id, user.first_name, phone)
        passengers[user.id] = passenger
        
        await update.message.reply_text(
            f"✅ Поездка создана!\n\n"
            f"Номер поездки: {trip_id}\n"
            f"Маршрут: {direction}\n"
            f"Дата: {date}\n"
            f"Время: {time}\n"
            f"Телефон: {phone}\n\n"
            f"Водители получат уведомление о вашей поездке."
        )
        
        # Notify all drivers about the new trip
        await notify_drivers_about_trip(context, trip)
        
    else:
        # This is for driver info collection after responding to a trip
        driver_name = context.user_data.get('driver_name', user.first_name)
        driver_car = context.user_data.get('driver_car', 'Не указан')
        
        # Create driver record if doesn't exist
        if user.id not in drivers:
            driver = Driver(user.id, driver_name, driver_car, phone)
            drivers[user.id] = driver
        
        # Get the trip that driver is responding to
        trip_id = context.user_data.get('responding_to_trip')
        if trip_id and trip_id in trips:
            trip = trips[trip_id]
            passenger_id = trip.user_id
            
            # Store the respond
            active_responds[trip_id] = {
                'passenger_id': passenger_id,
                'driver_id': user.id
            }
            
            # Send driver info to passenger
            keyboard = [
                [InlineKeyboardButton("Написать", callback_data=f'message_driver_{user.id}')],
                [InlineKeyboardButton("Принять", callback_data=f'accept_driver_{user.id}_{passenger_id}')],
                [InlineKeyboardButton("Отклонить", callback_data=f'decline_driver_{user.id}_{passenger_id}')],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            message = f"🚗 Новый отклик на вашу поездку!\n\n"
            message += f"Водитель: {driver_name}\n"
            message += f"Автомобиль: {driver_car}\n"
            message += f"Телефон для связи: {phone}\n\n"
            
            try:
                await context.bot.send_message(
                    chat_id=passenger_id,
                    text=message,
                    reply_markup=reply_markup
                )
                await update.message.reply_text("Ваш отклик отправлен пассажиру!")
            except Exception as e:
                logger.error(f"Error sending driver response: {e}")
                await update.message.reply_text("Ошибка при отправке отклика. Попробуйте снова.")
    
    # Clear user data
    context.user_data.clear()
    return ConversationHandler.END

async def notify_drivers_about_trip(context: ContextTypes.DEFAULT_TYPE, trip: Trip):
    """Notify all registered drivers about a new passenger trip"""
    if not drivers:
        # If no drivers registered, inform the passenger
        try:
            await context.bot.send_message(
                chat_id=trip.user_id,
                text="ℹ️ Пока нет зарегистрированных водителей. Попробуйте позже."
            )
        except Exception as e:
            logger.error(f"Error notifying passenger: {e}")
        return
    
    # Send notification to each driver
    for driver_id, driver in drivers.items():
        try:
            keyboard = [
                [InlineKeyboardButton(
                    f"Поездка №{trip.trip_id} / {trip.direction}", 
                    callback_data=f'trip_card_{trip.trip_id}'
                )]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await context.bot.send_message(
                chat_id=driver_id,
                text=f"Новая поездка от пассажира:\n\n"
                     f"Маршрут: {trip.direction}\n"
                     f"Дата: {trip.date}\n"
                     f"Время: {trip.time}",
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.error(f"Error notifying driver {driver_id}: {e}")

async def show_available_trips(query, context: ContextTypes.DEFAULT_TYPE):
    """Show available trips to drivers"""
    available_trips = [trip for trip in trips.values() if trip.user_type == 'passenger' and trip.status == 'active']
    
    if not available_trips:
        await query.edit_message_text("Нет доступных поездок от пассажиров.")
        return
    
    message = "Доступные поездки от пассажиров:\n\n"
    keyboard = []
    
    for trip in available_trips:
        message += f"• Поездка №{trip.trip_id} | {trip.direction} | {trip.date} | {trip.time}\n"
        keyboard.append([InlineKeyboardButton(
            f"Поездка №{trip.trip_id} / {trip.direction}", 
            callback_data=f'trip_card_{trip.trip_id}'
        )])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(message, reply_markup=reply_markup)

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel current operation"""
    context.user_data.clear()
    await update.message.reply_text(
        'Операция отменена.',
        reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END

def main():
    """Run the bot."""
    # Create the Application and pass it your bot's token
    application = Application.builder().token("YOUR_TELEGRAM_BOT_TOKEN_HERE").build()

    # Create conversation handler for trip creation
    conv_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(button_handler, pattern='^create_passenger_trip$|^create_driver_trip$|^direction_'),
            CallbackQueryHandler(button_handler, pattern='^respond_trip_'),  # For driver responding
        ],
        states={
            CHOOSING_DIRECTION: [CallbackQueryHandler(button_handler, pattern='^direction_')],
            WAITING_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_date)],
            WAITING_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_time)],
            WAITING_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_phone)],
            DRIVER_CHOOSING_ACTION: [
                CallbackQueryHandler(button_handler, pattern='^message_passenger_|^message_driver_|^respond_trip_|^back_to_trips$')
            ]
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(conv_handler)
    application.add_handler(CallbackQueryHandler(button_handler))

    # Run the bot until the user presses Ctrl-C
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()