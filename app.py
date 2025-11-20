from flask import Flask, render_template, request, redirect, url_for,flash
from flask_sqlalchemy import SQLAlchemy
import os
from sqlalchemy import create_engine
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
# 1. 初始化 Flask 应用
app = Flask(__name__)

# 2. 配置数据库连接
# 格式: 'postgresql://username:password@host:port/database_name'
DB_USER = 'postgres'  # 你创建的用户名
DB_PASSWORD = '1234'  # 你设置的密码
DB_HOST = 'localhost'  # 或者你的数据库服务器IP
DB_PORT = '5432'  # PostgreSQL 默认端口
DB_NAME = 'postgres'  # 你创建的数据库名

app.config['SQLALCHEMY_DATABASE_URI'] = f'postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False  # 关闭不必要的性能警告
app.config['SECRET_KEY'] = os.urandom(24)

# 3. 初始化 SQLAlchemy ORM
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # 指定未登录用户访问受保护页面时，应重定向到哪个登录视图
login_manager.login_message = "请先登录以访问此页面。"
login_manager.login_message_category = "error"

# Flask-Login 需要一个 user_loader 函数来从 session 中加载用户
@login_manager.user_loader
def load_user(user_id):
    return Admin.query.get(int(user_id))


# --- 2. 定义数据模型 (Models) ---
class Student(db.Model):
    __tablename__ = 'students'
    student_id = db.Column(db.String(20), primary_key=True, comment='学号')
    name = db.Column(db.String(50), nullable=False, comment='姓名')
    gender = db.Column(db.String(2), comment='性别')
    class_name = db.Column(db.String(50), comment='班级')

    # 以后可以加 password 字段用于登录

    def __repr__(self):
        return f'<Student {self.name}>'


class Teacher(db.Model):
    __tablename__ = 'teachers'
    teacher_id = db.Column(db.String(20), primary_key=True, comment='教师号')
    name = db.Column(db.String(50), nullable=False, comment='姓名')
    title = db.Column(db.String(50), comment='职称')

    # 以后可以加 password 字段

    def __repr__(self):
        return f'<Teacher {self.name}>'


class Course(db.Model):
    __tablename__ = 'courses'
    course_id = db.Column(db.String(20), primary_key=True, comment='课程号')
    course_name = db.Column(db.String(100), nullable=False, comment='课程名')
    credit = db.Column(db.Integer, comment='学分')

    # 建立与教师表的关系 (一对多)
    teacher_id = db.Column(db.String(20), db.ForeignKey('teachers.teacher_id'))
    teacher = db.relationship('Teacher', backref=db.backref('courses', lazy=True))

    def __repr__(self):
        return f'<Course {self.course_name}>'


class Enrollment(db.Model):
    __tablename__ = 'enrollments'
    enrollment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    score = db.Column(db.Float, comment='成绩')

    # 建立与学生和课程表的关系 (多对多)
    student_id = db.Column(db.String(20), db.ForeignKey('students.student_id'))
    course_id = db.Column(db.String(20), db.ForeignKey('courses.course_id'))

    student = db.relationship('Student', backref=db.backref('enrollments', lazy=True))
    course = db.relationship('Course', backref=db.backref('enrollments', lazy=True))

    def __repr__(self):
        return f'<Enrollment {self.student.name} - {self.course.course_name}>'

# Admin 模型需要继承 UserMixin，这是 Flask-Login 的要求
class Admin(UserMixin, db.Model):
    __tablename__ = 'admins'
    id = db.Column(db.Integer, primary_key=True) # 使用自增整数作为主键
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False) # 存储密码的哈希值

    # 设置密码的方法
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    # 校验密码的方法
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<Admin {self.username}>'



# --- 3. 创建数据库表的命令 ---
# 这是一个CLI命令，用于初始化数据库。
# 在终端中运行 `flask db-init` 即可创建所有表。
@app.cli.command('db-init')
def db_init():
    """Creates all database tables."""
    with app.app_context():
        db.create_all()
    print("Database tables created.")


@app.cli.command('create-admin')
def create_admin():
    """Creates the admin user."""
    from getpass import getpass
    username = input("请输入管理员用户名: ")
    password = getpass("请输入管理员密码: ")

    admin = Admin.query.filter_by(username=username).first()
    if admin:
        print(f"错误: 管理员 '{username}' 已存在。")
        return

    new_admin = Admin(username=username)
    new_admin.set_password(password)
    db.session.add(new_admin)
    db.session.commit()
    print(f"管理员 '{username}' 创建成功！")

# 1. READ: 显示所有学生列表
@app.route('/students')
@login_required
def list_students():
    # 从数据库查询所有学生记录，并按学号排序
    students = Student.query.order_by(Student.student_id).all()
    # 渲染模板，并将学生列表数据传递给前端
    return render_template('students.html', students=students)


# 2. CREATE: 添加新学生
@app.route('/student/form/', methods=['GET', 'POST'])  # 用于添加新学生
@app.route('/student/form/<string:student_id>', methods=['GET', 'POST'])  # 用于编辑现有学生
@login_required
def upsert_student(student_id=None):
    if student_id:
        # 如果 URL 中有 student_id，说明是编辑模式
        student = Student.query.get_or_404(student_id)
        is_new = False
        title = f"编辑学生: {student.name}"
    else:
        # 没有 student_id，说明是添加模式
        student = Student()  # 创建一个空的 Student 对象用于表单
        is_new = True
        title = "添加新学生"

    if request.method == 'POST':
        # 从提交的表单中获取数据
        if is_new:
            # 如果是新添加，需要从表单获取 student_id
            student.student_id = request.form.get('student_id')
            # 检查学号是否已存在
            if Student.query.get(student.student_id):
                flash(f'错误：学号 {student.student_id} 已存在！', 'error')
                # 出错后，重新渲染表单，并保留用户已输入的数据
                return render_template('student_form.html', student=student, is_new=is_new, title=title)

        # 更新或设置其他字段
        student.name = request.form.get('name')
        student.gender = request.form.get('gender')
        student.class_name = request.form.get('class_name')

        # 基础验证
        if not student.student_id or not student.name:
            flash('错误：学号和姓名不能为空！', 'error')
            return render_template('student_form.html', student=student, is_new=is_new, title=title)

        # 根据是添加还是编辑，执行不同的数据库操作
        if is_new:
            db.session.add(student)
            flash(f'学生 {student.name} 添加成功！', 'success')
        else:
            flash(f'学生 {student.name} 的信息已更新。', 'success')

        db.session.commit()
        # 成功后重定向到学生列表页
        return redirect(url_for('list_students'))

    # 如果是 GET 请求，直接渲染表单页面
    return render_template('student_form.html', student=student, is_new=is_new, title=title)

# 4. DELETE: 删除学生
@app.route('/students/delete/<string:student_id>', methods=['POST'])
@login_required
def delete_student(student_id):
    # 根据 ID 获取要删除的学生对象
    student_to_delete = Student.query.get_or_404(student_id)
    try:
        # 从数据库会话中删除对象并提交
        db.session.delete(student_to_delete)
        db.session.commit()
        flash(f'学生 {student_to_delete.name} 已被删除。', 'success')
    except Exception as e:
        # 如果删除失败（例如，因为该学生还有关联的选课记录，导致外键约束失败）
        db.session.rollback()  # 回滚事务
        flash(f'删除失败，可能该学生有关联的选课记录。错误: {str(e)}', 'error')

    return redirect(url_for('list_students'))


# 1. READ: 显示所有教师列表
@app.route('/teachers')
@login_required
def list_teachers():
    teachers = Teacher.query.order_by(Teacher.teacher_id).all()
    return render_template('teachers.html', teachers=teachers)


@app.route('/teacher/edit/', methods=['GET', 'POST'])  # 添加路由
@app.route('/teacher/edit/<string:teacher_id>', methods=['GET', 'POST'])  # 编辑路由
@login_required
def edit_teacher(teacher_id=None):
    if teacher_id:
        # 编辑模式
        teacher = Teacher.query.get_or_404(teacher_id)
        is_new = False
    else:
        # 添加模式
        teacher = Teacher()  # 创建一个空的 Teacher 对象
        is_new = True

    if request.method == 'POST':
        # 从表单获取数据
        if is_new:
            # 如果是新添加，需要获取 teacher_id
            teacher.teacher_id = request.form.get('teacher_id')
            # 检查教师号是否已存在
            if Teacher.query.get(teacher.teacher_id):
                flash(f'错误：教师号 {teacher.teacher_id} 已存在！', 'error')
                return render_template('teacher_form.html', teacher=teacher, is_new=is_new, title="添加教师")

        teacher.name = request.form.get('name')
        teacher.title = request.form.get('title')

        if not teacher.teacher_id or not teacher.name:
            flash('错误：教师号和姓名不能为空！', 'error')
            return render_template('teacher_form.html', teacher=teacher, is_new=is_new,
                                   title="添加教师" if is_new else f"编辑教师: {teacher.name}")

        if is_new:
            db.session.add(teacher)
            flash(f'教师 {teacher.name} 添加成功！', 'success')
        else:
            flash(f'教师 {teacher.name} 的信息已更新。', 'success')

        db.session.commit()
        return redirect(url_for('list_teachers'))

    # GET 请求
    title = "添加新教师" if is_new else f"编辑教师: {teacher.name}"
    return render_template('teacher_form.html', teacher=teacher, is_new=is_new, title=title)



# 4. DELETE: 删除教师
@app.route('/teachers/delete/<string:teacher_id>', methods=['POST'])
@login_required
def delete_teacher(teacher_id):
    teacher_to_delete = Teacher.query.get_or_404(teacher_id)
    try:
        # 检查是否有课程关联到这个教师
        if teacher_to_delete.courses:
            flash(f'删除失败：教师 {teacher_to_delete.name} 仍有关联的课程，请先处理这些课程。', 'error')
        else:
            db.session.delete(teacher_to_delete)
            db.session.commit()
            flash(f'教师 {teacher_to_delete.name} 已被删除。', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除时发生未知错误: {str(e)}', 'error')

    return redirect(url_for('list_teachers'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    # 如果用户已经登录，直接重定向到首页
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = Admin.query.filter_by(username=username).first()

        if admin and admin.check_password(password):
            login_user(admin)  # 关键函数，处理登录和 session
            flash('登录成功！', 'success')
            return redirect(url_for('index'))  # 登录后跳转到首页
        else:
            flash('用户名或密码无效。', 'error')

    return render_template('login.html')


@app.route('/logout')
@login_required  # 必须登录才能访问登出链接
def logout():
    logout_user()  # 关键函数，处理登出和清理 session
    flash('您已成功登出。', 'success')
    return redirect(url_for('login'))


@app.route('/courses')
@login_required
def list_courses():
    # 使用 .options(joinedload(Course.teacher)) 来执行预加载（JOIN查询）
    # 这样可以避免在模板循环中为每个课程单独查询教师，提高效率
    from sqlalchemy.orm import joinedload
    courses = Course.query.options(joinedload(Course.teacher)).order_by(Course.course_id).all()
    return render_template('course.html', courses=courses)


# CREATE & UPDATE: 统一处理添加和编辑课程
@app.route('/course/form/', methods=['GET', 'POST'])
@app.route('/course/form/<string:course_id>', methods=['GET', 'POST'])
@login_required
def upsert_course(course_id=None):
    if course_id:
        course = Course.query.get_or_404(course_id)
        is_new = False
        title = f"编辑课程: {course.course_name}"
    else:
        course = Course()
        is_new = True
        title = "添加新课程"

    # 查询所有教师，用于填充表单的下拉菜单
    all_teachers = Teacher.query.order_by(Teacher.name).all()

    if request.method == 'POST':
        if is_new:
            course.course_id = request.form.get('course_id')
            if Course.query.get(course.course_id):
                flash(f'错误：课程号 {course.course_id} 已存在！', 'error')
                return render_template('course_form.html', course=course, all_teachers=all_teachers, is_new=is_new,
                                       title=title)

        course.course_name = request.form.get('course_name')
        course.credit = request.form.get('credit')
        course.teacher_id = request.form.get('teacher_id')  # 直接从下拉菜单获取 teacher_id

        if not course.course_id or not course.course_name:
            flash('错误：课程号和课程名不能为空！', 'error')
            return render_template('course_form.html', course=course, all_teachers=all_teachers, is_new=is_new,
                                   title=title)

        if is_new:
            db.session.add(course)
            flash(f'课程 {course.course_name} 添加成功！', 'success')
        else:
            flash(f'课程 {course.course_name} 的信息已更新。', 'success')

        db.session.commit()
        return redirect(url_for('list_courses'))

    return render_template('course_form.html', course=course, all_teachers=all_teachers, is_new=is_new, title=title)


# DELETE: 删除课程
@app.route('/courses/delete/<string:course_id>', methods=['POST'])
@login_required
def delete_course(course_id):
    course_to_delete = Course.query.get_or_404(course_id)
    try:
        # 检查是否有学生选了这门课
        if course_to_delete.enrollments:
            flash(f'删除失败：课程《{course_to_delete.course_name}》已有学生选修，请先处理选课记录。', 'error')
        else:
            db.session.delete(course_to_delete)
            db.session.commit()
            flash(f'课程《{course_to_delete.course_name}》已被删除。', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除时发生未知错误: {str(e)}', 'error')

    return redirect(url_for('list_courses'))


@app.route('/student/<string:student_id>/enrollments', methods=['GET', 'POST'])
@login_required
def manage_enrollments(student_id):
    # 1. 获取当前操作的学生对象
    student = Student.query.get_or_404(student_id)

    if request.method == 'POST':
        # --- 处理表单提交 ---
        # 2. 获取表单提交过来的、所有被勾选的课程ID列表
        # request.form.getlist('course_ids') 会获取所有 name='course_ids' 的复选框的值
        selected_course_ids = set(request.form.getlist('course_ids'))

        # 3. 获取该学生当前已经选了的所有课程ID
        currently_enrolled_ids = {enrollment.course_id for enrollment in student.enrollments}

        # 4. 计算出需要新增的选课 (在新选中的，但不在当前已选的)
        ids_to_add = selected_course_ids - currently_enrolled_ids
        for course_id in ids_to_add:
            enrollment = Enrollment(student_id=student.student_id, course_id=course_id)
            db.session.add(enrollment)

        # 5. 计算出需要删除的选课 (在当前已选的，但不在新选中的)
        ids_to_remove = currently_enrolled_ids - selected_course_ids
        if ids_to_remove:
            # 批量删除
            Enrollment.query.filter(
                Enrollment.student_id == student.student_id,
                Enrollment.course_id.in_(ids_to_remove)
            ).delete(synchronize_session=False)

        db.session.commit()
        flash(f'学生 {student.name} 的选课信息已更新。', 'success')
        return redirect(url_for('list_students'))

    # --- 如果是 GET 请求，显示页面 ---
    # 6. 查询系统中的所有课程
    from sqlalchemy.orm import joinedload
    all_courses = Course.query.options(joinedload(Course.teacher)).order_by(Course.course_id).all()

    # 7. 获取该学生当前已选的所有课程的ID，用于在模板中默认勾选
    enrolled_course_ids = {enrollment.course_id for enrollment in student.enrollments}

    return render_template(
        'enrollments.html',
        student=student,
        all_courses=all_courses,
        enrolled_course_ids=enrolled_course_ids
    )


@app.route('/course/<string:course_id>/grades', methods=['GET', 'POST'])
@login_required
def grade_entry(course_id):
    # 1. 获取当前操作的课程对象
    course = Course.query.get_or_404(course_id)

    # 2. 获取所有选修了这门课的选课记录 (Enrollment)
    #    并使用 joinedload 预加载学生信息，提高效率
    from sqlalchemy.orm import joinedload
    enrollments = Enrollment.query.filter_by(course_id=course_id) \
        .options(joinedload(Enrollment.student)) \
        .order_by(Enrollment.student_id).all()

    if request.method == 'POST':
        # --- 处理表单提交 ---
        # 3. 遍历所有选课记录，从表单中找到对应的成绩并更新
        for enrollment in enrollments:
            student_id = enrollment.student_id
            # 构造每个输入框的 name
            form_field_name = f'score_{student_id}'
            # 从 request.form 中获取成绩字符串
            score_str = request.form.get(form_field_name)

            # 4. 数据校验和转换
            if score_str:  # 如果输入框不为空
                try:
                    score = float(score_str)
                    # 可以在这里添加更多校验，比如成绩范围
                    if 0 <= score <= 100:
                        enrollment.score = score
                    else:
                        flash(f'学号 {student_id} 的成绩 "{score_str}" 无效（必须在0-100之间），未保存。', 'error')
                except ValueError:
                    flash(f'学号 {student_id} 的成绩 "{score_str}" 不是有效数字，未保存。', 'error')
            else:  # 如果输入框为空，表示要清空成绩
                enrollment.score = None

        db.session.commit()
        flash(f'课程《{course.course_name}》的成绩已更新。', 'success')
        # 成功后重定向回同一页面，以便教师可以立即看到更新后的结果
        return redirect(url_for('grade_entry', course_id=course_id))

    # --- 如果是 GET 请求，显示页面 ---
    return render_template(
        'grade_entry.html',
        course=course,
        enrollments=enrollments
    )


@app.route('/courses/<string:course_id>/students', methods=['GET', 'POST'])
@login_required
def manage_course_students(course_id):
    # 1. 获取当前操作的课程对象
    course = Course.query.get_or_404(course_id)

    # 2. 处理 POST 请求 (保存数据)
    if request.method == 'POST':
        # 获取表单中所有被勾选的学生ID，并转换成集合
        selected_student_ids = set(request.form.getlist('student_ids'))

        # 获取当前这门课已有的学生ID集合
        currently_enrolled_ids = {enrollment.student_id for enrollment in course.enrollments}

        try:
            # A. 计算需要添加的学生
            ids_to_add = selected_student_ids - currently_enrolled_ids
            for student_id in ids_to_add:
                new_enrollment = Enrollment(student_id=student_id, course_id=course_id)
                db.session.add(new_enrollment)

            # B. 计算需要移除的学生
            ids_to_remove = currently_enrolled_ids - selected_student_ids
            if ids_to_remove:
                Enrollment.query.filter(
                    Enrollment.course_id == course_id,
                    Enrollment.student_id.in_(ids_to_remove)
                ).delete(synchronize_session=False)

            # 一次性提交所有更改
            db.session.commit()
            flash(f'课程《{course.course_name}》的学生名单已更新。', 'success')
        except Exception as e:
            db.session.rollback()  # 如果出错，回滚所有操作
            flash(f'更新失败: {str(e)}', 'error')

        return redirect(url_for('list_courses'))

    # 3. 处理 GET 请求 (展示页面)

    # A. 获取所有学生 (用于显示列表)
    all_students = Student.query.order_by(Student.student_id).all()

    # B. 获取当前这门课已经选修的学生ID (用于让复选框默认打钩)
    # 我们可以直接利用 course.enrollments 关系来获取
    enrolled_student_ids = {enrollment.student_id for enrollment in course.enrollments}

    return render_template('course_students.html',
                           course=course,
                           all_students=all_students,
                           enrolled_student_ids=enrolled_student_ids)
# --- 4. 基础路由 ---
@app.route('/')
def index():
    return render_template('index.html')


if __name__ == '__main__':
    app.run(debug=True)