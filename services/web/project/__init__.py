import os

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
)
from flask_sqlalchemy import SQLAlchemy
from markupsafe import escape
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from project.translation import sentences as translation


app = Flask(__name__)
app.config.from_object("project.config.Config")
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
db = SQLAlchemy(app)




def current_user_id():
    username = session.get("username")
    if username is None:
        return None
    return db.session.execute(
        text("SELECT id_users FROM credentials WHERE username = :username"),
        {"username": username},
    ).scalar()


def base_context(**extra):
    username = session.get("username")
    context = {
        "translation": translation,
        "language": session.get("language", "en"),
        "is_logged_in": username is not None,
        "username": username,
        "user_id": current_user_id(),
    }
    context.update(extra)
    return context


def spelling_suggestion(query):
    term = query.strip().lower()
    if not term:
        return None
    suggestion = db.session.execute(
        text(
            "SELECT word FROM words WHERE word % :q "
            "ORDER BY similarity(word, :q) DESC LIMIT 1"
        ),
        {"q": term},
    ).scalar()
    if suggestion is not None and suggestion != term:
        return suggestion
    return None


@app.route("/")
def index():
    page = request.args.get("page", 1, type=int)
    if page < 1:
        page = 1

    per_page = 20
    offset = (page - 1) * per_page

    rows = db.session.execute(
        text(
            "SELECT t.id_tweets AS id, t.text AS text, "
            "t.created_at AS timestamp, u.screen_name AS username "
            "FROM tweets AS t "
            "JOIN users AS u ON u.id_users = t.id_users "
            "ORDER BY t.created_at DESC "
            "LIMIT :limit OFFSET :offset"
        ),
        {"limit": per_page, "offset": offset},
    ).mappings().all()
    messages = [dict(row) for row in rows]

    username = session.get("username")
    user_id = None
    if username is not None:
        user_id = db.session.execute(
            text("SELECT id_users FROM credentials WHERE username = :username"),
            {"username": username},
        ).scalar()

    return render_template(
        "index.html",
        translation=translation,
        language=session.get("language", "en"),
        is_logged_in=username is not None,
        username=username,
        user_id=user_id,
        messages=messages,
        prev_page=page - 1 if page > 1 else None,
        next_page=page + 1,
    )


@app.route("/static/<path:filename>")
def staticfiles(filename):
    return send_from_directory(app.config["STATIC_FOLDER"], filename)


@app.route("/media/<path:filename>")
def mediafiles(filename):
    return send_from_directory(app.config["MEDIA_FOLDER"], filename)


@app.route("/upload", methods=["GET", "POST"])
def upload_file():
    if request.method == "POST":
        file = request.files["file"]
        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config["MEDIA_FOLDER"], filename))
    return """
    <!doctype html>
    <title>upload new File</title>
    <form action="" method=post enctype=multipart/form-data>
      <p><input type=file name=file><input type=submit value=Upload>
    </form>
    """


@app.route("/create_user", methods=["GET", "POST"])
@app.route("/create_account", methods=["GET", "POST"])
def create_account():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        error_message = None
        if not username or not password:
            error_message = "Username and password are required."
        elif password != confirm_password:
            error_message = "Passwords do not match."
        else:
            taken = db.session.execute(
                text("SELECT 1 FROM credentials WHERE username = :username"),
                {"username": username},
            ).scalar()
            if taken is not None:
                error_message = "Username already exists."
        if error_message is None:
            new_user_id = db.session.execute(
                text(
                    "INSERT INTO users (screen_name) VALUES (:screen_name) "
                    "RETURNING id_users"
                ),
                {"screen_name": username},
            ).scalar()
            db.session.execute(
                text(
                    "INSERT INTO credentials (id_users, username, password_hash) "
                    "VALUES (:id_users, :username, :password_hash)"
                ),
                {
                    "id_users": new_user_id,
                    "username": username,
                    "password_hash": generate_password_hash(password),
                },
            )
            db.session.commit()
            session["username"] = username
            return redirect("/")
        return render_template(
            "create_user.html", **base_context(error_message=error_message)
        )
    return render_template("create_user.html", **base_context())


@app.route("/login", methods=["GET", "POST"])
def login():
    tried_to_login = False
    login_successful = False
    if request.method == "POST":
        tried_to_login = True
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        password_hash = db.session.execute(
            text("SELECT password_hash FROM credentials WHERE username = :username"),
            {"username": username},
        ).scalar()
        if password_hash is not None and check_password_hash(password_hash, password):
            session["username"] = username
            login_successful = True
            return redirect("/")
    return render_template(
        "login.html",
        **base_context(
            tried_to_login=tried_to_login,
            login_successful=login_successful,
        ),
    )


@app.route("/logout")
def logout():
    session.pop("username", None)
    return render_template("logout.html", **base_context())


@app.route("/create_message", methods=["GET", "POST"])
def create_message():
    user_id = current_user_id()
    if user_id is None:
        return redirect("/login")
    if request.method == "POST":
        body = request.form.get("text") or ""
        db.session.execute(
            text(
                "INSERT INTO tweets (id_users, text, created_at) "
                "VALUES (:id_users, :text, NOW())"
            ),
            {"id_users": user_id, "text": body},
        )
        db.session.commit()
        return redirect("/")
    return render_template("create_message.html", **base_context())


@app.route("/message/<int:message_id>", methods=["POST"])
def delete_message(message_id):
    user_id = current_user_id()
    if user_id is None:
        return redirect("/login")
    db.session.execute(
        text("DELETE FROM tweets WHERE id_tweets = :id AND id_users = :id_users"),
        {"id": message_id, "id_users": user_id},
    )
    db.session.commit()
    return redirect("/")


@app.route("/delete_user", methods=["GET", "POST"])
def delete_user():
    user_id = current_user_id()
    if user_id is None:
        return redirect("/login")
    if request.method == "POST":
        db.session.execute(
            text("DELETE FROM tweets WHERE id_users = :id"), {"id": user_id}
        )
        db.session.execute(
            text("DELETE FROM credentials WHERE id_users = :id"), {"id": user_id}
        )
        db.session.execute(
            text("DELETE FROM users WHERE id_users = :id"), {"id": user_id}
        )
        db.session.commit()
        session.pop("username", None)
        return redirect("/")
    return render_template("delete_user.html", **base_context())


@app.route("/search", methods=["GET"])
@app.route("/search_messages", methods=["GET"])
def search_messages():
    query = request.args.get("query")
    if query is None:
        return render_template("query.html", **base_context())
    page = request.args.get("page", 1, type=int)
    if page < 1:
        page = 1
    per_page = 20
    offset = (page - 1) * per_page
    rows = db.session.execute(
        text(
            "SELECT t.id_tweets AS id, t.created_at AS timestamp, "
            "u.screen_name AS username, "
            "ts_headline('english', t.text, plainto_tsquery('english', :q), "
            "'StartSel=[[[MARK, StopSel=MARK]]], HighlightAll=true') AS text "
            "FROM tweets t JOIN users u ON u.id_users = t.id_users "
            "WHERE to_tsvector('english', t.text) @@ plainto_tsquery('english', :q) "
            "ORDER BY to_tsvector('english', t.text) "
            "<=> plainto_tsquery('english', :q) "
            "LIMIT 20 OFFSET :offset"
        ),
        {"q": query, "offset": offset},
    ).mappings().all()
    messages = []
    for row in rows:
        message = dict(row)
        message["html"] = (
            str(escape(message["text"] or ""))
            .replace("[[[MARK", "<mark>")
            .replace("MARK]]]", "</mark>")
        )
        messages.append(message)
    suggestion = None
    if query.strip():
        suggestion = spelling_suggestion(query)
    return render_template(
        "results.html",
        **base_context(
            messages=messages,
            query=query,
            suggestion=suggestion,
            prev_page=page - 1 if page > 1 else None,
            next_page=page + 1,
        ),
    )


@app.route("/messages_json")
def messages_json():
    rows = db.session.execute(
        text(
            "SELECT t.id_tweets AS id, t.text AS text, t.created_at AS timestamp, "
            "u.screen_name AS username "
            "FROM tweets AS t JOIN users AS u ON u.id_users = t.id_users "
            "ORDER BY t.created_at DESC LIMIT 20"
        )
    ).mappings().all()
    return jsonify(messages=[dict(row) for row in rows])


@app.route("/profile/<int:profile_id>", methods=["GET", "POST"])
def profile(profile_id):
    row = db.session.execute(
        text("SELECT id_users, screen_name, description FROM users WHERE id_users = :id"),
        {"id": profile_id},
    ).mappings().first()
    if row is None:
        return redirect("/")
    if request.method == "POST":
        if current_user_id() == profile_id:
            db.session.execute(
                text("UPDATE users SET description = :d WHERE id_users = :id"),
                {"d": request.form.get("description") or "", "id": profile_id},
            )
            db.session.commit()
        return redirect("/profile/" + str(profile_id))
    recent_messages = db.session.execute(
        text(
            "SELECT text, created_at AS timestamp FROM tweets "
            "WHERE id_users = :id ORDER BY created_at DESC LIMIT 10"
        ),
        {"id": profile_id},
    ).mappings().all()
    return render_template(
        "profile.html",
        **base_context(
            user_username=row["screen_name"],
            description=row["description"] or "",
            recent_messages=[dict(message) for message in recent_messages],
        ),
    )


@app.route("/change_password", methods=["GET", "POST"])
def change_password():
    user_id = current_user_id()
    if user_id is None:
        return redirect("/login")
    error_message = None
    if request.method == "POST":
        current_password = request.form.get("current_password") or ""
        new_password = request.form.get("new_password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        password_hash = db.session.execute(
            text("SELECT password_hash FROM credentials WHERE id_users = :id"),
            {"id": user_id},
        ).scalar()
        if password_hash is None or not check_password_hash(
            password_hash, current_password
        ):
            error_message = "Current password is incorrect."
        elif not new_password or new_password != confirm_password:
            error_message = "New passwords do not match."
        else:
            db.session.execute(
                text(
                    "UPDATE credentials SET password_hash = :password_hash "
                    "WHERE id_users = :id"
                ),
                {
                    "password_hash": generate_password_hash(new_password),
                    "id": user_id,
                },
            )
            db.session.commit()
            return redirect("/")
    return render_template(
        "change_password.html", **base_context(error_message=error_message)
    )


@app.route("/switch_language", methods=["POST"])
def switch_language():
    language = request.form.get("language")
    if language in ("en", "fr", "de"):
        session["language"] = language
    return redirect(request.referrer or "/")
