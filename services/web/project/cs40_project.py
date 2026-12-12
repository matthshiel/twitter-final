'''
This is a "hello world" flask webpage.
During the last 2 weeks of class,
we will be modifying this file to demonstrate all of flask's capabilities.
This file will also serve as "starter code" for your Project 5 Twitter webpage.

NOTE:
the module flask is not built-in to python,
so you must run pip install in order to get it.
After doing do, this file should "just work".
'''

import sqlite3
from flask import Flask, render_template, request, url_for, make_response, redirect
app = Flask(__name__)

# Anything that starts with a @ is called a "decorator" in python.
# Decorators modify the functions that follow them.
# The flask library uses decorators to convert functions into *routes*.
# A route is a *path* that is visible in the web server.
@app.route('/')
def root():
    username = request.cookies.get('username')
    print('username=', username)
    password = request.cookies.get('password')
    print('password=', password)

    is_logged_in = db_check_username_password(username, password)
    print('is_logged_in=', is_logged_in)

    con = sqlite3.connect('twitter_clone.db')
    cur = con.cursor()
    sql = """
    SELECT messages.text, messages.timestamp, users.username, users.age, messages.id
    FROM messages
    JOIN users ON messages.username = users.username
    ORDER BY messages.timestamp DESC;
    """
    cur.execute(sql)
    messages = [
        {
            'text': row[0],
            'timestamp': row[1],
            'username': row[2],
            'age': row[3],
            'id': row[4]

        }
        for row in cur.fetchall()
    ]
    con.close()
    return render_template(
        'index.html', 
        messages=messages, 
        image_url=url_for('static', filename='image.jpg'),
        is_logged_in=is_logged_in,
        username=username
        )


def verify_login_info():
    '''
    Return True if the user is correctly logged in.
    '''
    # Do the username/password checks.
    # request.args.get is tfor the GET method
    #request.form.get is for the POST method
    username = request.form.get('username')
    print('username=', username)
    password = request.form.get('password')
    print('password=', password)

    login_successful = db_check_username_password(username, password)

    return username, password, login_successful

def check():
    '''
    Return True if the user is correctly logged in.
    '''
    # Do the username/password checks.
    # request.args.get is tfor the GET method
    #request.form.get is for the POST method
    username = request.cookies.get('username')
    print('username=', username)
    password = request.cookies.get('password')
    print('password=', password)

    login_successful = db_check_username_password(username, password)

    return username, password, login_successful


def db_check_username(username):
    '''
    Check if the username exists in the database.
    '''
    con = sqlite3.connect('twitter_clone.db')
    cur = con.cursor()
    sql = """
    SELECT id FROM users WHERE username=?;
    """
    cur.execute(sql, [username])
    for row in cur.fetchall():
        print('row[0]=', row[0])
        return row[0]
    return None

def db_check_username_password(username, password):
    login_successful = False
    con = sqlite3.connect('twitter_clone.db')
    cur = con.cursor()
    sql = """
    SELECT password, id FROM users WHERE username=?;
    """
    cur.execute(sql, [username])
    for row in cur.fetchall():
        print('row[0]=', row[0])
        if password == row[0]:
            login_successful = True
            print('login_successful = True')
    return login_successful

@app.route('/login', methods=['GET', 'POST'])
def login():
    # the request.args.get will give us the query parameters
    # NOTE:
    # request (singular) use in flask to process the query args
    # requests (plural) download from the internet
    if request.method == 'POST':
        username, password, login_successful = verify_login_info()
        if login_successful:
            # set a cookie when you return from a route
            response = make_response(redirect('/'))
            response.set_cookie('username', username)
            response.set_cookie('password', password)
            return response
            
    else:
        username, password, login_successful = check()

    if username is None and password is None:
        tried_to_login = False
    else:
        tried_to_login = True
    #set a cookie when you return from a route
    template_string =  render_template(
        'login.html', 
        login_successful=login_successful,
        tried_to_login=tried_to_login,
        username = username if login_successful else None,
        is_logged_in=login_successful,
        )
    response = make_response(template_string)
    
    #Don't let anyone set their username/password to "no_user" or "no_password"
    return response


@app.route('/logout')
def logout():
    response = make_response(redirect('/'))
    response.set_cookie('username', '', expires =0)
    response.set_cookie('password', '', expires =0)
    return response


# urls have the form of scheme://hostname/route
# scheme = http
# hostname = 127.0.0.1:5000
# route = /example
@app.route('/example')
def example():
    text = 'example'
    return text

@app.route('/message/<int:message_id>', methods = ['POST'])
def delete_message(message_id):
    username, password, is_logged_in = check()
    if not is_logged_in:
        return "You must be logged in to delete a message."

    con = sqlite3.connect('twitter_clone.db')
    cur = con.cursor()

    # Check if the current user owns the message
    sql_check_owner = """
    SELECT username FROM messages WHERE id=?;
    """
    cur.execute(sql_check_owner, [message_id])
    result = cur.fetchone()

    if result is None:
        con.close()
        return "Message not found."

    message_owner = result[0]
    if message_owner != username:
        con.close()
        return "You do not have permission to delete this message."

    # Proceed to delete the message
    sql_delete = """
    DELETE FROM messages WHERE id=?;
    """
    cur.execute(sql_delete, [message_id])
    con.commit()
    con.close()
    return redirect('/')

@app.route('/create_message', methods=['GET', 'POST'])
def create_message():
    username, password, is_logged_in = check()

    if request.method == 'POST':
        if not is_logged_in:
            return "You must be logged in to create a message."
        # Logic to handle message creation
        user_id = db_check_username(username)
        text = request.form.get('text')
        con = sqlite3.connect('twitter_clone.db')
        cur = con.cursor()
        sql = """
        INSERT INTO messages (username, text, user_id, timestamp) VALUES (?, ?, ?, datetime('now'));
        """
        cur.execute(sql, [username, text, user_id])
        con.commit()
        con.close()
        return "Message created successfully!"
    return render_template('create_message.html', username=username, is_logged_in=is_logged_in)

@app.route('/delete_user', methods=['GET', 'POST'])
def delete_user():
    username, password, is_logged_in = check()
    if not is_logged_in:
        return "You must be logged in to delete a user."

    if request.method == 'POST':
        # Logic to handle user deletion
        con = sqlite3.connect('twitter_clone.db')
        cur = con.cursor()
        sql = """
        DELETE FROM users WHERE username=?;
        """
        cur.execute(sql, [username])
        con.commit()
        con.close()
        response = make_response(redirect('/'))
        response.set_cookie('username', '', expires=0)
        response.set_cookie('password', '', expires=0)
        return response

    return render_template('delete_user.html', username=username, is_logged_in=is_logged_in)

@app.route('/create_user', methods=['GET', 'POST'])
def create_user():
    username, password, is_logged_in = check()
    if is_logged_in:
        return "You are already logged in. Please log out to create a new user."

    if request.method == 'POST':
        # Logic to handle user creation
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        age = request.form.get('age')

        if password != confirm_password:
            return "Passwords do not match. Please try again."

        already_exists = db_check_username(username)
        if already_exists:
            return "Username already exists. Please choose a different username."

        con = sqlite3.connect('twitter_clone.db')
        cur = con.cursor()
        sql = """
        INSERT INTO users (username, password, age) VALUES (?, ?, ?);
        """
        cur.execute(sql, [username, password, age])
        con.commit()
        con.close()
        response = make_response(redirect('/'))
        response.set_cookie('username', username)
        response.set_cookie('password', password)
        return response

    return render_template('create_user.html')

app.run()

#our next and last task :
#session "persistence"
#website knows who you are once you login in until end of session
#we do this using cookies
#cookies is information stores in the web browser
#we will store the username/password inside the web browser
