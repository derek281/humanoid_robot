# Organize robotics chapters

**User:** Anonymous  
**Created:** 9/26/2026 1:19:22  
**Updated:** 9/26/2026 6:36:21  
**Exported:** 9/26/2026 6:41:29  
**Link:** [https://chatgpt.com/c/6ab78009-84ac-83eb-9b8f-75c1ff6a1dfd](https://chatgpt.com/c/6ab78009-84ac-83eb-9b8f-75c1ff6a1dfd)  

## Prompt:
9/26/2026, 1:21:47 AM

I am a professor.
I am teaching inrtroduction to robotics

chapter 1. Introductin to robotics
cahpter 2 . robot mechanism
chatper 3. robot kinematics and dynamics
chapter 4. robot planning
chapter 4. robot control

## Response:
9/26/2026, 1:21:52 AM

For an **Introduction to Robotics** university course, your chapter sequence is strong. I would correct the numbering and organize it as follows:

### Introduction to Robotics - Suggested Course Structure

**Chapter 1. Introduction to Robotics**  
This chapter establishes the basic concepts and terminology of robotics. It can cover the definition and history of robots, classifications of robots, robot components and architecture, degrees of freedom, workspaces, coordinate systems, actuators, sensors, end effectors, industrial and service robots, collaborative robots, mobile robots, and current trends such as AI-enabled and autonomous robotics.

**Chapter 2. Robot Mechanisms**  
This chapter focuses on the physical construction of robots. Topics can include links and joints, serial and parallel mechanisms, Cartesian, cylindrical, spherical, SCARA, articulated and delta robots, mobile robot mechanisms, transmissions, gears, harmonic drives, belts and screws, electric/hydraulic/pneumatic actuators, grippers, mechanical stiffness, backlash, payload, speed, accuracy and repeatability.

**Chapter 3. Robot Kinematics and Dynamics**  
This is the mathematical foundation of the course. I suggest covering coordinate frames, rotation matrices, homogeneous transformations, Denavit-Hartenberg notation, forward kinematics, inverse kinematics, Jacobians, velocity relationships, singularities, static forces, Newton-Euler dynamics, Lagrangian dynamics and basic robot dynamic models.

A useful progression is:

$$
q
\rightarrow
T(q)
\rightarrow
J(q)
\rightarrow
\dot{x}=J(q)\dot q
\rightarrow
\tau=M(q)\ddot q+C(q,\dot q)\dot q+g(q)
$$

where $q$ represents joint variables, $T$ the end-effector transformation, $J$ the Jacobian and $\tau$ the joint forces or torques.

**Chapter 4. Robot Planning**  
This chapter connects robot geometry with autonomous motion. It can cover configuration space, workspace versus joint space, point-to-point motion, trajectory generation, polynomial trajectories, trapezoidal and S-curve velocity profiles, Cartesian trajectory planning, obstacle avoidance, collision detection, graph-search methods such as A*, sampling-based methods such as PRM and RRT, and introductory task planning.

**Chapter 5. Robot Control**  
The final chapter can introduce control from joint-level servos to more advanced robot controllers. Topics can include feedback control, PID control, joint-space control, trajectory tracking, computed-torque control, feedforward and feedback control, Cartesian-space control, force control, impedance/admittance control, stability concepts and practical industrial robot servo architectures.

A particularly useful control equation for students is

$$
\tau
=
M(q)v+C(q,\dot q)\dot q+g(q)
$$

with

$$
v=
\ddot q_d+
K_d(\dot q_d-\dot q)+
K_p(q_d-q),
$$

which introduces the idea of **computed-torque control** while connecting directly to Chapter 3.

For an introductory course, I would teach the chapters in the conceptual sequence

$$
\boxed{
\text{Robot}
\rightarrow
\text{Mechanism}
\rightarrow
\text{Kinematics/Dynamics}
\rightarrow
\text{Planning}
\rightarrow
\text{Control}
}
$$

so students gradually answer five fundamental questions: **What is a robot? How is it built? How does it move? How should it move? How do we make it follow that motion?**

If you want to develop this as a complete university textbook or lecture course, I can next prepare **Chapter 1: Introduction to Robotics** in professor-level detail, including lecture content, equations, figures/diagrams, examples, classroom exercises, homework problems, and PowerPoint-ready material.

## Prompt:
9/26/2026, 1:32:44 AM

I am a professor.
I am teaching inrtroduction to robotics

chapter 1. Introductin to robotics
1-1. the overview and history of robot and robotics
1-2. the architcture of robot and robotics
cahpter 2 . robot mechanism
2-1 overview of robot mechanism
2-2 the construction parts of mechanism
chatper 3. robot kinematics and dynamics
3-1 the representaion of position and atitude
3-2 Homogeneous Transformation
3-3 robot kinematics
3-4 robot inverse kinematics
3-5 robot veloicty kinematics

3-6 Newton -euler dynmics
3-7 Largrangain dynamics
3-8 robot singlariteds
chapter 4. robot planning
4-1 the overview of robot planning
4-2 the robot path planning
4-3 the robot trajectory planning
chapter 5. robot control
5-1 overview of robot contorl
5-2 robot independatnt joint contorl
5-3 robot inverse dyanmic contoirl
5-4 robust contoirl
5-5 adaptive contorl
5-6 Froce contorl
chapter 6. the Implement of  robot

this is my lecture's architecutre
I will make the lecture script. section by section

underatatnd?

## Response:
9/26/2026, 1:32:51 AM

Yes, I understand.

You want to build a complete **Introduction to Robotics lecture script**, **section by section**, following your course architecture exactly:

- **Chapter 1. Introduction to Robotics**
  - 1-1. Overview and History of Robots and Robotics
  - 1-2. Architecture of Robots and Robotics

- **Chapter 2. Robot Mechanism**
  - 2-1. Overview of Robot Mechanisms
  - 2-2. Construction Parts of Robot Mechanisms

- **Chapter 3. Robot Kinematics and Dynamics**
  - 3-1. Representation of Position and Attitude
  - 3-2. Homogeneous Transformation
  - 3-3. Robot Kinematics
  - 3-4. Robot Inverse Kinematics
  - 3-5. Robot Velocity Kinematics
  - 3-6. Newton-Euler Dynamics
  - 3-7. Lagrangian Dynamics
  - 3-8. Robot Singularities

- **Chapter 4. Robot Planning**
  - 4-1. Overview of Robot Planning
  - 4-2. Robot Path Planning
  - 4-3. Robot Trajectory Planning

- **Chapter 5. Robot Control**
  - 5-1. Overview of Robot Control
  - 5-2. Independent Joint Control
  - 5-3. Inverse Dynamics Control
  - 5-4. Robust Control
  - 5-5. Adaptive Control
  - 5-6. Force Control

- **Chapter 6. Implementation of Robots**

For each section, I can prepare it as an actual **professor’s lecture script**, not just a short summary: concepts, equations, derivations where needed, diagrams to draw on slides/board, worked examples, teaching notes, key terms, and review questions.

We can proceed **one section per chat**, starting with **1-1. Overview and History of Robots and Robotics**.

## Prompt:
9/26/2026, 1:34:01 AM

start first section

## Response:
9/26/2026, 1:34:01 AM

## 1-1. Overview and History of Robots and Robotics

### 1. Introduction

Robotics is an interdisciplinary field that combines mechanical engineering, electrical and electronic engineering, computer science, control engineering, artificial intelligence, sensing, and system integration.

A **robot** is generally understood as a programmable machine capable of sensing its environment, processing information, and performing physical actions to accomplish a task.

A useful conceptual representation is

$$
\boxed{\text{Robot}=\text{Mechanism}+\text{Actuation}+\text{Sensing}+\text{Control}+\text{Intelligence}}
$$

This definition immediately distinguishes a modern robot from an ordinary machine.

A traditional machine may repeatedly execute one fixed mechanical motion. A robot, however, normally has some degree of programmability, adaptability, sensing, or autonomous decision-making.

---

# 1.1.1 What is a Robot?

There is no single definition accepted for every type of robot, because robots range from industrial manipulators to autonomous vehicles, surgical robots, drones, humanoids, and microscopic robots.

For teaching purposes, we can define a robot as:

> A programmable electromechanical system that interacts with the physical environment through sensing and actuation in order to perform specified tasks automatically or semi-autonomously.

The essential characteristics are therefore:

1. **Physical embodiment**  
   A robot exists as a physical system and interacts with the real world.

2. **Programmability**  
   Its behavior can be changed by software, commands, or taught motion.

3. **Sensing**  
   It obtains information about itself or its surroundings.

4. **Actuation**  
   It generates motion or force through motors, hydraulic actuators, pneumatic actuators, or other devices.

5. **Control**  
   It regulates motion and behavior using feedback and algorithms.

6. **Task execution**  
   It performs useful actions such as manipulation, transportation, inspection, welding, assembly, surgery, or exploration.

---

# 1.1.2 What is Robotics?

**Robotics** is the science and engineering of designing, building, controlling, programming, analyzing, and applying robots.

Robotics includes several major technical areas:

$$
\boxed{
\text{Robotics}
=
\text{Mechanics}
+
\text{Kinematics}
+
\text{Dynamics}
+
\text{Control}
+
\text{Sensing}
+
\text{Planning}
+
\text{AI}
}
$$

These topics are closely connected to the structure of your lecture course.

For example:

- Robot mechanism → Chapter 2
- Kinematics and dynamics → Chapter 3
- Motion planning → Chapter 4
- Control → Chapter 5
- System implementation → Chapter 6

Therefore, the entire lecture can be viewed as a systematic decomposition of a robot.

---

# 1.1.3 Robot as a System

A robot should be understood not simply as a mechanical arm but as a complete system.

A general robot system can be represented as

$$
\boxed{
\text{Environment}
\rightarrow
\text{Sensors}
\rightarrow
\text{Controller}
\rightarrow
\text{Actuators}
\rightarrow
\text{Robot Mechanism}
}
$$

with feedback from the mechanism and environment to the sensors.

A simplified feedback structure is

$$
r(t)
\rightarrow
\boxed{\text{Controller}}
\rightarrow
u(t)
\rightarrow
\boxed{\text{Robot}}
\rightarrow
y(t)
$$

where

- $r(t)$: desired command
- $u(t)$: control input
- $y(t)$: actual robot output

The error is

$$
e(t)=r(t)-y(t)
$$

and the controller tries to minimize this error.

This concept will later become fundamental in Chapter 5.

---

# 1.1.4 Fundamental Components of a Robot

Most robotic systems contain six fundamental elements.

### 1. Mechanical structure

The mechanical structure provides the robot's physical body.

Examples include:

- links
- joints
- wheels
- legs
- grippers
- arms
- frames
- transmissions

For a manipulator,

$$
q=
\begin{bmatrix}
q_1&q_2&\cdots&q_n
\end{bmatrix}^T
$$

is normally used to represent the joint configuration.

---

### 2. Actuators

Actuators convert energy into mechanical motion.

Common actuator types are:

- electric motors
- hydraulic cylinders
- hydraulic motors
- pneumatic cylinders
- pneumatic rotary actuators
- shape-memory actuators
- piezoelectric actuators

Electric motors dominate modern general-purpose robotics.

Common motor types include:

- DC motors
- AC servo motors
- brushless DC motors
- stepper motors
- direct-drive torque motors

---

### 3. Sensors

Sensors provide information about the robot and environment.

They may be divided into:

#### Proprioceptive sensors

They measure the robot's own state.

Examples:

- encoders
- resolvers
- current sensors
- torque sensors
- IMUs

#### Exteroceptive sensors

They measure the external environment.

Examples:

- cameras
- LiDAR
- ultrasonic sensors
- radar
- proximity sensors
- tactile sensors
- force/torque sensors

---

### 4. Controller

The controller is the computational center of the robot.

Its functions include:

- trajectory generation
- servo control
- sensor processing
- logic control
- communication
- error handling
- collision checking

---

### 5. Software

Modern robots rely heavily on software.

Software can operate at several levels:

$$
\text{Mission planning}
\rightarrow
\text{Task planning}
\rightarrow
\text{Motion planning}
\rightarrow
\text{Trajectory generation}
\rightarrow
\text{Servo control}
$$

---

### 6. End effector

The end effector interacts directly with the task or environment.

Examples:

- gripper
- welding torch
- spray gun
- screwdriver
- cutter
- suction cup
- surgical tool
- inspection probe

---

# 1.1.5 Classification of Robots

Robots can be classified using several different criteria.

## A. Classification by mechanical structure

### Cartesian robot

The Cartesian robot uses three orthogonal linear axes.

Typical configuration:

$$
PPP
$$

where $P$ represents a prismatic joint.

Advantages:

- simple kinematics
- high rigidity
- high positioning accuracy

Applications:

- CNC loading
- gantry handling
- palletizing
- 3D printing

---

### Cylindrical robot

Typical arrangement:

$$
RPP
$$

where $R$ denotes a revolute joint.

Its workspace is approximately cylindrical.

---

### Spherical or polar robot

Typical arrangement:

$$
RRP
$$

Its workspace resembles part of a sphere.

---

### SCARA robot

SCARA means:

**Selective Compliance Assembly Robot Arm**

It normally contains two horizontal revolute joints and one vertical linear motion.

Typical applications:

- assembly
- electronics manufacturing
- pick-and-place

---

### Articulated robot

This is the most common industrial robot.

A typical 6-axis robot has

$$
RRRRRR
$$

joint configuration.

It resembles a human arm.

---

### Parallel robot

Parallel robots contain several kinematic chains connecting the base and moving platform.

Examples include:

- Delta robot
- Stewart platform

Advantages:

- high stiffness
- low moving mass
- high acceleration

---

# 1.1.6 Classification by Mobility

Robots may also be divided into stationary and mobile robots.

### Fixed-base robots

Examples:

- industrial manipulators
- SCARA robots
- welding robots
- assembly robots

### Mobile robots

Mobile robots move through their environment.

Examples include:

- wheeled robots
- tracked robots
- legged robots
- aerial robots
- underwater robots

---

# 1.1.7 Classification by Level of Autonomy

A robot may operate under different levels of human involvement.

### Teleoperated robot

The human directly controls the robot.

Examples:

- bomb disposal robots
- some surgical systems
- underwater remotely operated vehicles

### Semi-autonomous robot

The robot performs some functions automatically but still requires human commands or supervision.

### Autonomous robot

The robot can sense, plan, decide, and act with limited direct human control.

Conceptually,

$$
\text{Autonomy}
=
\text{Perception}
+
\text{Decision}
+
\text{Planning}
+
\text{Control}
$$

---

# 1.1.8 Industrial and Service Robots

A very useful broad distinction is between industrial robots and service robots.

## Industrial robot

Industrial robots are mainly used in manufacturing environments.

Typical tasks are:

- welding
- painting
- assembly
- machine tending
- palletizing
- material handling
- inspection

Industrial robots usually emphasize:

- repeatability
- reliability
- cycle time
- payload
- stiffness

---

## Service robot

Service robots perform useful tasks outside conventional industrial automation.

Examples:

- delivery robots
- cleaning robots
- rehabilitation robots
- surgical robots
- agricultural robots
- inspection robots

---

# 1.1.9 Important Robot Performance Terms

Students should become familiar with several basic performance concepts from the beginning.

### Degrees of Freedom

The number of independent variables needed to completely specify a robot configuration is its number of degrees of freedom.

For a serial robot,

$$
q=
\begin{bmatrix}
q_1&q_2&\cdots&q_n
\end{bmatrix}^T
$$

where $n$ is normally the number of independent joints.

A general rigid body in three-dimensional space has six degrees of freedom:

$$
3\ \text{translation}+3\ \text{rotation}
$$

---

### Workspace

The workspace is the set of points or poses that the robot can reach.

We distinguish between:

- reachable workspace
- dexterous workspace

---

### Accuracy

Accuracy describes how close the actual position is to the commanded position.

If

$$
x_d
$$

is the desired position and

$$
x_a
$$

is the actual position, then the positioning error can be expressed as

$$
e_x=x_d-x_a
$$

---

### Repeatability

Repeatability describes how closely a robot returns to the same position under repeated commands.

A robot may have excellent repeatability but poorer absolute accuracy.

This distinction is extremely important in industrial robotics.

---

### Payload

Payload is the maximum mass or load that can be safely manipulated under specified operating conditions.

---

### Speed and acceleration

Robot productivity is strongly influenced by its maximum velocity and acceleration.

However, higher speed creates additional challenges involving

$$
\text{inertia},\quad
\text{vibration},\quad
\text{servo stability},\quad
\text{structural flexibility}
$$

---

# 1.1.10 Why Robots Are Used

Robots are introduced when automation provides advantages in one or more of the following areas:

- productivity
- repeatability
- quality
- precision
- safety
- flexibility
- operation in hazardous environments
- continuous operation
- labor substitution for repetitive tasks

The ideal application is often summarized by the traditional concept of the "3D" tasks:

- **Dirty**
- **Dangerous**
- **Dull**

Modern robotics adds tasks that are also:

- difficult
- delicate
- highly precise

---

# 1.1.11 Historical Origins of Robotics

Humans have attempted to create automatic machines for centuries.

The development of robotics did not begin directly with electronic computers. It evolved gradually from mechanical automation.

A simplified historical sequence is

$$
\boxed{
\text{Automata}
\rightarrow
\text{Automatic Machines}
\rightarrow
\text{Servo Systems}
\rightarrow
\text{Industrial Robots}
\rightarrow
\text{Intelligent Robots}
}
$$

---

# 1.1.12 Ancient Automata

Ancient civilizations developed mechanical devices that could reproduce simple movements.

Examples included:

- water-driven mechanisms
- mechanical figures
- automatic doors
- moving statues
- clock mechanisms

These devices were not robots in the modern sense because they lacked programmability, sensors, and computational control.

However, they introduced an important idea:

> A mechanical system can reproduce purposeful motion automatically.

---

# 1.1.13 Development of Mechanical Automation

During the Industrial Revolution, machines became increasingly automated.

Important developments included:

- mechanical governors
- automatic looms
- machine tools
- cam-controlled mechanisms
- automatic production equipment

The Jacquard loom is historically important because punched cards were used to control weaving patterns.

This introduced a fundamental concept:

$$
\boxed{\text{Machine behavior can be specified by stored instructions}}
$$

That principle later became central to computing and robotics.

---

# 1.1.14 Origin of the Word "Robot"

The term **robot** became widely known from the 1920 play *R.U.R. - Rossum's Universal Robots* by Czech writer Karel Čapek.

The word was derived from the Czech word associated with forced labor or work.

The robots described in the play were artificial workers, although they were closer to artificial biological beings than today's electromechanical robots.

The importance of the term lies in its association with the idea of an artificial worker.

---

# 1.1.15 Origin of the Word "Robotics"

The term **robotics** became popular through science-fiction writer Isaac Asimov during the 1940s.

Asimov used robotics as a term for the science or study of robots.

His science fiction also introduced the famous fictional "Three Laws of Robotics."

These laws are historically influential in popular discussions about robot ethics, although they are not engineering control laws.

---

# 1.1.16 Development of Feedback Control

The development of modern robotics required progress in automatic control.

A major concept was negative feedback.

Consider a controlled system:

$$
e(t)=r(t)-y(t)
$$

The control input can be expressed simply as

$$
u(t)=K e(t)
$$

The system continuously measures its actual behavior and corrects deviations from the desired behavior.

Servo systems became crucial in:

- aircraft
- radar
- machine tools
- industrial automation
- later, robotic systems

---

# 1.1.17 Numerical Control and Robotics

The development of numerical control machine tools in the mid-20th century also contributed strongly to robotics.

NC systems demonstrated that machine motion could be determined numerically.

A commanded trajectory could be represented as

$$
q_d(t)
$$

and servo systems could move machine axes to follow the command.

Robotics inherited many technologies from machine tools, including:

- servo motors
- position encoders
- motion controllers
- trajectory interpolation
- precision transmissions

---

# 1.1.18 Birth of the Industrial Robot

One of the major milestones in robotics was the development of the programmable industrial manipulator.

George Devol developed the idea of a programmable material-handling machine during the 1950s.

Joseph Engelberger later worked with Devol to commercialize industrial robots.

The early **Unimate** robot became historically significant because it demonstrated the practical use of programmable manipulators in manufacturing.

Early applications included:

- die casting
- material transfer
- hazardous handling operations

These early robots were large, hydraulically actuated, and relatively simple compared with modern systems.

---

# 1.1.19 First Generation of Industrial Robots

Early industrial robots mainly performed predetermined motions.

They typically had:

- limited sensing
- point-to-point control
- hydraulic actuation
- relatively simple programming

The general control concept was

$$
\boxed{
\text{Teach positions}
\rightarrow
\text{Store positions}
\rightarrow
\text{Replay motion}
}
$$

This teach-and-repeat principle remains important even in modern industrial robotics.

---

# 1.1.20 Development of Electric Robots

Electric servo motors gradually replaced hydraulic systems in many robot applications.

Electric actuation provided several advantages:

- cleaner operation
- easier maintenance
- precise control
- high efficiency
- easier integration with electronic controllers

As power electronics and servo-drive technology improved, electric industrial robots became dominant.

---

# 1.1.21 Development of Robot Kinematics

As robot mechanisms became more complex, systematic mathematical descriptions became necessary.

A robot's forward kinematics can be expressed as

$$
x=f(q)
$$

where

- $q$: joint coordinates
- $x$: end-effector pose

The inverse problem is

$$
q=f^{-1}(x)
$$

These concepts form the core of Chapter 3.

---

# 1.1.22 Development of Robot Dynamics

For accurate high-speed control, the forces and torques required to produce motion must be modeled.

The standard manipulator dynamics equation is

$$
\boxed{
M(q)\ddot q+C(q,\dot q)\dot q+g(q)+\tau_f=\tau
}
$$

where

- $M(q)$: inertia matrix
- $C(q,\dot q)\dot q$: Coriolis and centrifugal terms
- $g(q)$: gravity vector
- $\tau_f$: friction
- $\tau$: actuator torque

This mathematical structure underlies modern robot control.

---

# 1.1.23 Development of Robot Sensors

Early industrial robots operated mainly in structured environments.

As sensor technology improved, robots could perceive more information about the environment.

Important technologies included:

- machine vision
- force sensors
- tactile sensing
- laser scanners
- depth cameras
- inertial sensors

The robot changed from an open-loop automatic manipulator into a sensor-based intelligent system.

---

# 1.1.24 Development of Mobile Robotics

Robotics expanded beyond stationary industrial manipulators.

Mobile robots introduced additional challenges:

- localization
- mapping
- navigation
- obstacle avoidance
- path planning

A mobile robot must answer three fundamental questions:

$$
\boxed{
\text{Where am I?}
}
$$

$$
\boxed{
\text{Where should I go?}
}
$$

$$
\boxed{
\text{How do I get there?}
}
$$

These questions correspond to localization, planning, and control.

---

# 1.1.25 Development of Autonomous Robots

As computing and AI improved, robots gained more autonomy.

An autonomous robot typically follows the information flow:

$$
\boxed{
\text{Sense}
\rightarrow
\text{Perceive}
\rightarrow
\text{Plan}
\rightarrow
\text{Act}
}
$$

This perception-planning-action cycle is a central concept in modern robotics.

---

# 1.1.26 Collaborative Robots

Traditional industrial robots are often separated from workers by fences or safety systems.

Collaborative robots, commonly called **cobots**, are designed to operate more closely with humans when appropriate safety requirements are met.

Important characteristics include:

- force limitation
- torque sensing
- collision detection
- reduced mass and inertia
- easier programming

Collaborative operation does not simply mean that a robot is small. It requires appropriate system-level safety design.

---

# 1.1.27 Intelligent Robotics

Modern robotics increasingly incorporates artificial intelligence.

Examples include:

- object recognition
- semantic perception
- speech interaction
- learning-based manipulation
- reinforcement learning
- autonomous navigation
- task planning

A modern intelligent robot may therefore be represented as

$$
\boxed{
\text{Robot Intelligence}
=
\text{Perception}
+
\text{Reasoning}
+
\text{Learning}
+
\text{Planning}
+
\text{Action}
}
$$

---

# 1.1.28 Major Application Areas

Today, robots are used in many fields.

### Manufacturing

- welding
- painting
- assembly
- inspection
- machine tending
- palletizing

### Logistics

- warehouse transportation
- automated storage
- sorting
- delivery

### Medicine

- robot-assisted surgery
- rehabilitation
- hospital logistics

### Agriculture

- harvesting
- spraying
- crop inspection
- autonomous tractors

### Construction

- robotic bricklaying
- surveying
- demolition
- automated equipment

### Exploration

- planetary rovers
- underwater robots
- nuclear inspection robots

### Domestic applications

- vacuum-cleaning robots
- lawn-care robots
- domestic assistance

---

# 1.1.29 Evolution of Robotics

For students, the overall historical evolution can be summarized in generations.

### Generation 1 - Fixed-sequence automation

Characteristics:

- predetermined sequence
- little or no sensing
- repetitive tasks

### Generation 2 - Programmable industrial robots

Characteristics:

- teach-and-repeat
- servo drives
- programmable motions

### Generation 3 - Sensor-based robots

Characteristics:

- vision
- force sensing
- adaptive behavior

### Generation 4 - Intelligent and autonomous robots

Characteristics:

- perception
- planning
- learning
- autonomy

### Emerging generation - Human-centered and embodied intelligent systems

Current research increasingly combines:

- robotics
- AI
- multimodal perception
- language interfaces
- human-robot collaboration
- learning from demonstrations

---

# 1.1.30 Relationship Between Robotics and Other Fields

Robotics can be considered a convergence technology.

$$
\begin{array}{c}
\text{Mechanical Engineering}\\
\text{Electrical Engineering}\\
\text{Control Engineering}\\
\text{Computer Science}\\
\text{Artificial Intelligence}\\
\text{Sensor Technology}
\end{array}
\quad
\longrightarrow
\quad
\boxed{\text{Robotics}}
$$

This interdisciplinary nature explains why robotics is both challenging and powerful.

---

# 1.1.31 A Useful Conceptual Model for the Entire Course

At the beginning of the course, I recommend presenting the following model to students:

$$
\boxed{
\text{Task}
\rightarrow
\text{Planning}
\rightarrow
\text{Trajectory}
\rightarrow
\text{Control}
\rightarrow
\text{Actuator}
\rightarrow
\text{Mechanism}
}
$$

while sensor information flows in the reverse direction:

$$
\boxed{
\text{Environment}
\rightarrow
\text{Sensors}
\rightarrow
\text{State Estimation}
\rightarrow
\text{Planning/Control}
}
$$

These two information flows provide a roadmap for the whole lecture.

---

# 1.1.32 Example: Industrial Pick-and-Place Robot

Consider a six-axis robot that moves a component from a conveyor to a machine.

### Step 1 - Perception

A camera determines the object position:

$$
{}^W p_o=
\begin{bmatrix}
x_o\\
y_o\\
z_o
\end{bmatrix}
$$

### Step 2 - Planning

The robot determines a collision-free path.

### Step 3 - Inverse kinematics

Desired end-effector pose is converted to joint positions:

$$
q_d=f^{-1}(x_d)
$$

### Step 4 - Trajectory generation

A time-dependent command is generated:

$$
q_d(t)
$$

### Step 5 - Control

The controller calculates motor torque:

$$
\tau=M(q)\ddot q+C(q,\dot q)\dot q+g(q)
$$

### Step 6 - Manipulation

The end effector grasps and transfers the object.

This single example connects nearly every chapter in your course.

---

# 1.1.33 Main Historical Timeline for a Lecture Slide

A simplified timeline suitable for your lecture is:

| Period | Major development |
|---|---|
| Ancient period | Mechanical automata |
| 18th-19th centuries | Automatic mechanical machines |
| Early 20th century | Servo systems and automatic control |
| 1920 | Term "robot" popularized |
| 1940s | Term "robotics" popularized |
| 1950s | Programmable manipulator concepts |
| 1960s | Industrial robot deployment |
| 1970s | Electric servo robots and advanced manipulators |
| 1980s | Robot vision and flexible manufacturing |
| 1990s | Mobile robots and improved sensing |
| 2000s | Service robots and autonomous systems |
| 2010s | Collaborative robots and deep-learning perception |
| 2020s | AI-integrated, multimodal and increasingly autonomous robots |

---

# 1.1.34 Key Concepts Students Should Remember

At the end of Section 1-1, students should understand that:

1. A robot is a programmable physical system that senses and acts.
2. Robotics combines mechanics, electronics, control, computing, and AI.
3. Robots can be classified by mechanism, application, mobility, and autonomy.
4. The basic robot loop is

$$
\boxed{\text{Sense}\rightarrow\text{Compute}\rightarrow\text{Act}}
$$

5. Modern robotics developed from automation, control theory, numerical control, computing, and artificial intelligence.
6. The fundamental mathematical topics of robotics are kinematics, dynamics, planning, and control.
7. Modern robots are evolving from repetitive automation toward adaptable, sensor-rich autonomous systems.

---

## Suggested Blackboard Summary

For the last 5-10 minutes of the lecture, I would reduce the section to the following diagram:

$$
\boxed{
\textbf{ROBOT}
=
\text{Mechanism}
+
\text{Actuator}
+
\text{Sensor}
+
\text{Controller}
+
\text{Software}
}
$$

Then:

$$
\boxed{
\text{Sense}
\rightarrow
\text{Plan}
\rightarrow
\text{Control}
\rightarrow
\text{Act}
}
$$

and finally show how this maps to the course:

$$
\boxed{
\begin{array}{cc}
\text{Chapter 1} & \text{What is a robot?}\\
\downarrow &\\
\text{Chapter 2} & \text{How is it built?}\\
\downarrow &\\
\text{Chapter 3} & \text{How does it move?}\\
\downarrow &\\
\text{Chapter 4} & \text{How should it move?}\\
\downarrow &\\
\text{Chapter 5} & \text{How do we control it?}\\
\downarrow &\\
\text{Chapter 6} & \text{How do we implement it?}
\end{array}
}
$$

This gives students a clear mental map for the entire robotics course.

## Prompt:
9/26/2026, 1:38:26 AM

I want 70 min speech draft for every sections

## Response:
9/26/2026, 1:38:27 AM

Understood. From now on, I will prepare **every section as a complete approximately 70-minute lecture speech draft**, written so that you can actually teach from it in class.

For each section, I will use a structure like this:

- **0-5 min:** opening, motivation, learning objectives
- **5-15 min:** basic concepts and definitions
- **15-30 min:** main theory
- **30-45 min:** equations, models, and technical explanation
- **45-55 min:** examples and engineering applications
- **55-65 min:** deeper discussion, comparisons, common mistakes
- **65-70 min:** summary and review questions

The script will be in a **spoken professor style**, not only textbook notes. I will include transitions such as “Now let us consider…,” “This is important because…,” and “Please pay attention to this relationship…,” so you can use it directly during the lecture.

I will also include, where appropriate:

- board/slide equations;
- diagrams that should be shown;
- engineering examples;
- short questions to ask students;
- key terms to emphasize;
- numerical or conceptual examples;
- end-of-section summary;
- review questions.

So the first full lecture will be:

**Section 1-1. Overview and History of Robots and Robotics - 70-minute speech draft.**

We can proceed section by section in exactly that format.

## Prompt:
9/26/2026, 1:40:19 AM

start first section

## Response:
9/26/2026, 1:40:22 AM

Below is the first section written as a full **approximately 70-minute professor’s lecture speech draft**. It is designed to be spoken directly in class, with equations, transitions, examples, student questions, and suggested board/slide content.

**document: **

# Section 1-1. Overview and History of Robots and Robotics

## Lecture duration: approximately 70 minutes

---

## 0-5 min - Opening and Motivation

Good morning, everyone.

Today we begin our course, **Introduction to Robotics**.

Before we discuss mechanisms, kinematics, dynamics, planning, and control, we first need to answer two very basic questions:

**What is a robot?**

And:

**What is robotics?**

At first, these questions may appear simple. Most people have some image of a robot in their mind. Some may imagine an industrial robot arm. Some may think about humanoid robots. Some may think about autonomous vehicles, drones, robotic vacuum cleaners, surgical robots, or even fictional robots from movies.

But from an engineering point of view, we need a more precise understanding.

A robot is not simply a machine that moves.

A washing machine moves internally, but we do not normally call it a robot.

A CNC machine has several controlled axes and can execute programmed motion. It shares many technologies with robotics, but its function and architecture are more specialized.

A modern robot usually combines several capabilities.

Please look at this expression.

[Write on board]

$$
\boxed{
\text{Robot}
=
\text{Mechanism}
+
\text{Actuation}
+
\text{Sensing}
+
\text{Control}
+
\text{Computation}
}
$$

This simple expression already gives us a first picture of robotics.

A robot has a physical structure.

It needs actuators to move.

It uses sensors to observe itself or its environment.

It needs a control system to regulate motion.

And increasingly, it uses computation and software to make decisions.

During this course, we will study each of these components systematically.

Our course will answer several basic engineering questions.

First:

**How is a robot physically constructed?**

That will be Chapter 2.

Second:

**How can we mathematically describe its position and motion?**

That will be Chapter 3.

Third:

**How can a robot decide where to move?**

That will be Chapter 4.

Fourth:

**How can we force the actual robot to follow the desired motion?**

That will be Chapter 5.

Finally:

**How can all these ideas be implemented in a real robotic system?**

That will be Chapter 6.

So today's lecture is important because it gives you the overall map of the entire course.

By the end of today's lecture, you should understand:

1. what we mean by robot and robotics;
2. the major characteristics of robotic systems;
3. the main types of robots;
4. the historical development of robotics;
5. why robotics became an important engineering discipline;
6. how modern robotics developed from mechanics, control, computing, and artificial intelligence.

---

# 5-12 min - What Is a Robot?

Let us begin with the definition.

There is no single definition that perfectly includes every robot.

However, for this course, we can use the following engineering definition.

[Show on slide]

> A robot is a programmable physical system that can sense, process information, and act upon its environment in order to perform a task.

Let us examine this definition carefully.

The first important word is **programmable**.

A robot's behavior can normally be modified without completely redesigning the physical machine.

For example, an industrial robot can perform welding today and perhaps perform handling tomorrow, provided that the necessary end effector and software are changed.

The second important word is **physical**.

A robot is not only software.

It interacts with the physical world.

The third important concept is **sensing**.

Modern robots usually measure something.

They may measure:

- joint angle;
- joint velocity;
- motor current;
- force;
- distance;
- acceleration;
- images;
- temperature;
- pressure;
- object location.

The fourth concept is **action**.

A robot changes the physical world.

It may move an object, weld a part, paint a surface, walk, fly, inspect a pipeline, or assist a surgeon.

So we can simplify this further.

[Write]

$$
\boxed{
\text{Sense}
\rightarrow
\text{Think}
\rightarrow
\text{Act}
}
$$

This is one of the most useful conceptual models in robotics.

Let us consider an example.

Suppose an industrial robot must pick up a component moving on a conveyor.

The camera observes the component.

That is sensing.

The computer determines its position.

That is perception and computation.

The planner determines how the robot should reach the part.

That is planning.

The controller commands the joints.

That is control.

The motors move.

That is actuation.

The gripper closes around the component.

That is physical interaction.

So even a simple pick-and-place operation involves many parts of robotics.

Let me ask you a question.

**Is an automatic door a robot?**

Think for a moment.

It has a sensor.

It has a controller.

It has an actuator.

It reacts to the environment.

So in a very broad sense, it has robotic characteristics.

However, in engineering practice, we normally reserve the term robot for systems with more general programmability, flexibility, or motion capability.

Now consider another example.

**Is a CNC machining center a robot?**

Technically, it has servo axes, feedback, programming, and coordinated motion.

Many technologies are almost identical to robotics.

But a CNC machine is generally classified as a machine tool because its task and mechanical architecture are strongly specialized.

This shows that the boundary between robotics, automation, and mechatronics is not always sharp.

---

# 12-18 min - What Is Robotics?

Now let us define robotics.

Robotics is the interdisciplinary science and engineering of robot design, analysis, construction, programming, sensing, planning, and control.

Robotics is not a single branch of engineering.

It combines many disciplines.

[Write on board]

$$
\boxed{
\text{Robotics}
=
\text{Mechanical Engineering}
+
\text{Electrical Engineering}
+
\text{Control}
+
\text{Computer Science}
+
\text{AI}
}
$$

Mechanical engineering provides:

- mechanisms;
- machine elements;
- structural analysis;
- dynamics;
- materials;
- transmissions.

Electrical engineering provides:

- motors;
- drives;
- power electronics;
- sensors;
- embedded systems.

Control engineering provides:

- feedback;
- stability;
- servo control;
- trajectory tracking.

Computer science provides:

- programming;
- algorithms;
- operating systems;
- communication;
- data processing.

Artificial intelligence contributes:

- perception;
- learning;
- reasoning;
- task planning;
- decision-making.

Therefore, robotics is naturally interdisciplinary.

This is one reason why students sometimes find robotics difficult.

You cannot understand robotics only through mechanics.

You cannot understand it only through programming.

And you cannot understand it only through control theory.

You must connect all of them.

This course is designed to make those connections.

---

# 18-25 min - Basic Architecture of a Robot

Let us now examine the general structure of a robotic system.

A simplified robot architecture is:

[Draw]

$$
\boxed{
\text{Environment}
\rightarrow
\text{Sensors}
\rightarrow
\text{Controller}
\rightarrow
\text{Actuators}
\rightarrow
\text{Robot Mechanism}
}
$$

There is also feedback.

The robot observes the result of its actions.

Therefore, a more correct diagram is a closed loop.

[Draw feedback loop]

$$
r(t)
\rightarrow
\boxed{\text{Controller}}
\rightarrow
u(t)
\rightarrow
\boxed{\text{Robot}}
\rightarrow
y(t)
$$

with

$$
e(t)=r(t)-y(t)
$$

where

- $r(t)$ is the desired value;
- $y(t)$ is the measured actual value;
- $e(t)$ is the error;
- $u(t)$ is the control input.

For example, suppose we command a joint to rotate to 30 degrees.

Then

$$
q_d=30^\circ
$$

If the encoder reports

$$
q=28^\circ
$$

the position error is

$$
e=q_d-q=2^\circ
$$

The controller uses this error to generate motor torque.

This very simple idea is the foundation of servo control.

Later, in Chapter 5, we will study this mathematically.

Now let us identify the major parts of the robot.

---

## 1. Mechanical structure

The robot mechanism contains:

- links;
- joints;
- frames;
- bearings;
- transmissions;
- end effectors.

For a robot with $n$ joints, we often define the joint vector

$$
q=
\begin{bmatrix}
q_1&q_2&\cdots&q_n
\end{bmatrix}^{T}
$$

This vector tells us the configuration of the robot.

---

## 2. Actuators

Actuators create motion.

Examples include:

- electric motors;
- hydraulic actuators;
- pneumatic actuators.

Modern industrial robots usually use electric servo motors.

Why?

Because they provide:

- precise position control;
- high efficiency;
- good controllability;
- relatively easy maintenance.

---

## 3. Sensors

Sensors tell us what is happening.

We normally divide them into two groups.

### Internal sensors

These measure the robot itself.

Examples:

- encoders;
- motor current sensors;
- torque sensors;
- temperature sensors;
- accelerometers.

### External sensors

These observe the environment.

Examples:

- camera;
- LiDAR;
- radar;
- ultrasonic sensor;
- force sensor;
- tactile sensor.

---

## 4. Controller

The controller processes information and generates commands.

Its functions may include:

- servo control;
- trajectory generation;
- motion planning;
- communication;
- fault detection;
- safety control.

---

## 5. End effector

The end effector is the tool attached to the robot.

Examples:

- gripper;
- welding gun;
- spray gun;
- screwdriver;
- polishing tool;
- surgical tool.

A robot without an appropriate end effector may have no useful function.

---

# 25-34 min - Classification of Robots

Now let us classify robots.

There are many classification methods.

The first is according to mechanical structure.

## Cartesian robot

A Cartesian robot normally uses three prismatic joints.

We can represent the joint sequence as

$$
PPP
$$

where $P$ means prismatic joint.

The workspace is approximately rectangular.

Advantages include:

- simple kinematics;
- high stiffness;
- good accuracy.

Examples include:

- gantry robots;
- material handling systems;
- 3D printers.

---

## Cylindrical robot

A cylindrical robot may use an arrangement such as

$$
RPP
$$

where $R$ means revolute joint.

Its workspace is approximately cylindrical.

---

## Spherical or polar robot

A typical arrangement may be

$$
RRP
$$

Its workspace has a spherical character.

---

## SCARA robot

SCARA means:

**Selective Compliance Assembly Robot Arm.**

It is especially useful for high-speed assembly and pick-and-place operations.

SCARA robots are widely used in electronics and small-part assembly.

---

## Articulated robot

The articulated robot is probably the robot you most commonly see in factories.

A typical six-axis robot may be represented as

$$
RRRRRR
$$

This type has a structure somewhat similar to the human arm.

Six-axis robots are used for:

- welding;
- painting;
- machine tending;
- assembly;
- polishing;
- handling.

---

## Parallel robot

A parallel robot uses several kinematic chains simultaneously supporting the moving platform.

Examples include:

- Delta robots;
- Stewart platforms.

Parallel robots can have:

- high stiffness;
- low moving mass;
- very high acceleration.

The Delta robot, for example, is widely used for high-speed food and package handling.

---

# 34-40 min - Mobile, Legged, Aerial, and Other Robots

Robotics is much broader than industrial manipulators.

We also have mobile robots.

A mobile robot changes its position in the environment.

Mobile robots may use:

- wheels;
- tracks;
- legs.

A wheeled robot may have differential drive.

If the left and right wheel velocities are different, the robot turns.

Later, in advanced mobile robotics, we often model robot pose as

$$
x=
\begin{bmatrix}
x\\
y\\
\theta
\end{bmatrix}
$$

where $x$ and $y$ describe position and $\theta$ describes orientation.

Legged robots include:

- biped robots;
- quadrupeds;
- hexapods.

They are useful in irregular terrain but create difficult problems involving balance and dynamic control.

Aerial robots include:

- quadrotors;
- fixed-wing autonomous aircraft;
- hybrid systems.

Underwater robots include:

- ROVs;
- AUVs.

So the word "robot" today describes a huge family of machines.

---

# 40-45 min - Robot Performance Terms

Before discussing history, let us introduce some basic robot terminology.

## Degrees of Freedom

The number of independent variables required to describe robot configuration is called the number of degrees of freedom.

A rigid body in three-dimensional space generally has six degrees of freedom:

$$
3\text{ translational}+3\text{ rotational}
$$

These are often represented as

$$
x,\ y,\ z,\ \phi,\ \theta,\ \psi
$$

For a six-axis industrial robot, the six joints are designed to control a general position and orientation of the end effector.

---

## Workspace

The workspace is the set of points or poses that the robot can reach.

We may distinguish:

- reachable workspace;
- dexterous workspace.

The reachable workspace includes positions that can be reached in at least one orientation.

The dexterous workspace includes positions where the end effector can achieve a required range of orientations.

---

## Accuracy

Accuracy tells us how close the actual position is to the desired position.

$$
e=x_d-x_a
$$

---

## Repeatability

Repeatability tells us how closely the robot returns to the same point repeatedly.

This is important.

A robot can have good repeatability but imperfect absolute accuracy.

Imagine that we command the same point ten times and the robot repeatedly stops at almost the same place, but that place is 1 millimeter away from the theoretical position.

The repeatability may be excellent.

The accuracy is not.

Industrial robot manufacturers often emphasize repeatability because repetitive manufacturing tasks depend strongly on it.

---

## Payload

Payload is the maximum load the robot can manipulate under specified operating conditions.

Payload is not determined only by motor strength.

It also depends on:

- reach;
- torque;
- joint loading;
- acceleration;
- structural strength.

---

# 45-49 min - Why Do We Use Robots?

Why do engineers use robots?

There are several major reasons.

First, productivity.

Robots can work repeatedly with short cycle times.

Second, repeatability.

Robots can repeat programmed motions very consistently.

Third, safety.

Robots can perform tasks that are:

- hot;
- toxic;
- radioactive;
- explosive;
- physically dangerous.

Fourth, quality.

Consistent motion can improve process quality.

Fifth, flexibility.

A programmable robot can often be reconfigured for new tasks more easily than fixed automation.

Traditionally, robot applications were often described by the three Ds:

$$
\boxed{
\text{Dirty}
+
\text{Dangerous}
+
\text{Dull}
}
$$

Today, we can add more:

- delicate;
- difficult;
- highly precise.

For example, surgical robotics is not used because the task is dirty or dull.

It is used because the task requires controlled, precise interaction.

---

# 49-54 min - Historical Origins of Robotics

Now let us move to the history of robotics.

The idea of artificial machines that imitate life is very old.

Long before electronic computers existed, engineers and inventors created mechanical automata.

These included:

- moving figures;
- water-driven mechanisms;
- mechanical clocks;
- automatic musical devices.

These early machines were not robots in the modern engineering sense.

They did not have digital controllers or sophisticated sensors.

But they introduced an important idea:

**A machine can perform an apparently purposeful sequence of actions automatically.**

Later, during the Industrial Revolution, mechanical automation developed rapidly.

Factories introduced machines controlled by:

- cams;
- gears;
- linkages;
- governors.

One famous development was the Jacquard loom.

It used punched cards to control weaving patterns.

Why is that historically important?

Because it demonstrated that machine behavior could be changed by stored instructions.

This idea is very close to programming.

So one important historical path is:

$$
\boxed{
\text{Mechanical Automation}
\rightarrow
\text{Programmable Automation}
\rightarrow
\text{Robotics}
}
$$

---

# 54-57 min - Origin of the Word Robot

The word **robot** became widely known from Karel Čapek's 1920 play *R.U.R.*, meaning *Rossum's Universal Robots*.

The term was associated with the Czech word related to labor or forced work.

The robots in the play were not exactly mechanical robots like modern industrial machines, but the word became popular as a term for artificial workers.

This is important because, from the beginning, the idea of a robot was connected to the concept of carrying out human work automatically.

The term **robotics** later became popular through the science-fiction writer Isaac Asimov.

Asimov also introduced the well-known fictional Three Laws of Robotics.

These laws are not engineering equations, but they became culturally influential in discussions about robots and humans.

---

# 57-61 min - Servo Control and Numerical Control

The real technical foundations of modern robotics came from several engineering fields.

One was feedback control.

A robot must move to desired positions accurately.

This requires servo systems.

The fundamental idea is:

$$
e(t)=r(t)-y(t)
$$

and then the controller produces an input based on that error.

For example,

$$
u(t)=K e(t)
$$

This is the simplest proportional control idea.

The development of servo control during the twentieth century was crucial for robotics.

Another major development was numerical control.

NC machine tools demonstrated that machine motion could be programmed numerically.

The desired axis motion could be specified as

$$
q_d(t)
$$

and servo systems could make the machine follow the command.

Robotics inherited many technologies from machine tools:

- precision bearings;
- ball screws;
- servo motors;
- encoders;
- motion controllers;
- trajectory interpolation.

---

# 61-65 min - Birth of the Industrial Robot

The modern industrial robot emerged in the middle of the twentieth century.

George Devol developed concepts for programmable material-handling machines.

Joseph Engelberger worked to commercialize industrial robots.

One historically important early industrial robot was the **Unimate**.

It was used for industrial handling tasks, including operations associated with die casting.

Why was this important?

Because it demonstrated that a programmable manipulator could perform repetitive industrial tasks reliably.

Early industrial robots were quite different from modern ones.

Many used hydraulic actuators.

They had limited sensing.

They often performed point-to-point motion.

The basic idea was:

$$
\boxed{
\text{Teach}
\rightarrow
\text{Store}
\rightarrow
\text{Repeat}
}
$$

An operator taught the robot several points.

The robot stored them.

Then it repeated the sequence.

This teach-and-repeat concept is still used in industry today.

---

# 65-67 min - Evolution Toward Modern Robotics

Over time, robots became much more capable.

We can describe the development in several stages.

### First stage: fixed automation

The machine performed predetermined repetitive operations.

### Second stage: programmable robots

Robots could be taught different positions and sequences.

### Third stage: sensor-based robots

Vision, force sensing, and other sensors allowed robots to respond to changes.

### Fourth stage: autonomous robots

Robots gained capabilities such as:

- localization;
- mapping;
- path planning;
- decision-making.

### Current stage: intelligent robotics

Modern robots increasingly combine:

- machine vision;
- deep learning;
- natural-language interfaces;
- advanced planning;
- multimodal sensing;
- human-robot collaboration.

The general architecture has therefore evolved from

$$
\text{Program}
\rightarrow
\text{Motion}
$$

to

$$
\boxed{
\text{Sense}
\rightarrow
\text{Perceive}
\rightarrow
\text{Plan}
\rightarrow
\text{Control}
\rightarrow
\text{Act}
}
$$

---

# 67-69 min - Connecting the History to the Course

Now I want to connect today's lecture to the rest of the semester.

Suppose we have a six-axis robot performing pick-and-place.

First, the robot needs a mechanism.

That is Chapter 2.

Second, we need to describe where the robot hand is located.

That requires coordinate systems and transformations.

That is Chapter 3.

The forward kinematics can be written symbolically as

$$
x=f(q)
$$

where $q$ represents the joint variables and $x$ represents the end-effector pose.

The inverse problem is

$$
q=f^{-1}(x)
$$

Then we must generate a safe route to the target.

That is Chapter 4.

Finally, the motors must follow the desired trajectory.

That is Chapter 5.

A typical dynamic model is

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
$$

We will study this equation carefully later.

Then, in Chapter 6, we will examine how sensors, processors, drives, communication, software, and mechanical hardware are integrated into a complete robot.

So the entire course can be summarized by six questions:

[Write on board]

$$
\boxed{
\begin{array}{ll}
\text{Chapter 1:} & \text{What is a robot?}\\
\text{Chapter 2:} & \text{How is it constructed?}\\
\text{Chapter 3:} & \text{How does it move mathematically?}\\
\text{Chapter 4:} & \text{How should it move?}\\
\text{Chapter 5:} & \text{How do we control the motion?}\\
\text{Chapter 6:} & \text{How do we build the complete system?}
\end{array}
}
$$

---

# 69-70 min - Summary and Closing Questions

Let us finish today's lecture with the main points.

First, a robot is a programmable physical system that senses, processes information, and acts.

Second, robotics is an interdisciplinary field combining mechanics, electronics, control, computing, sensing, and artificial intelligence.

Third, robots can be classified in many ways:

- Cartesian;
- cylindrical;
- SCARA;
- articulated;
- parallel;
- mobile;
- legged;
- aerial;
- underwater.

Fourth, the development of robotics came from several historical streams:

$$
\boxed{
\text{Automation}
+
\text{Servo Control}
+
\text{Numerical Control}
+
\text{Computing}
+
\text{AI}
}
$$

Fifth, the key concept of a modern robot is the feedback interaction between perception and action.

The simplest model is

$$
\boxed{
\text{Sense}
\rightarrow
\text{Think}
\rightarrow
\text{Act}
}
$$

Before the next class, I want you to consider the following questions:

1. What characteristics distinguish a robot from an ordinary automatic machine?
2. Why is feedback important in robotics?
3. What is the difference between accuracy and repeatability?
4. Why did servo technology play such an important role in the development of robotics?
5. Why are modern robots considered interdisciplinary systems?
6. What are the major differences between an industrial manipulator and an autonomous mobile robot?
7. Which technologies do you think will have the greatest influence on the next generation of robots?

In the next section, **1-2 Architecture of Robots and Robotics**, we will move from the general concept of robots to the internal architecture of a complete robotic system.

We will examine how the mechanism, actuators, sensors, controller, communication system, power system, software, perception system, planning system, and safety system are connected.

That architecture will become the foundation for the remaining chapters of this course.

For the next sections, I will maintain this same **70-minute spoken-lecture format**, while making the mathematical sections such as kinematics, dynamics, planning, and control progressively more technical.

## Prompt:
9/26/2026, 1:43:42 AM

not in a textbox. give e this sectin again

## Response:
9/26/2026, 1:43:42 AM

Understood. I’ll give the full section again as normal text, not inside a writing block.

# Section 1-1. Overview and History of Robots and Robotics

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Motivation

Good morning, everyone.

Today we begin our course, **Introduction to Robotics**.

Before we discuss mechanisms, kinematics, dynamics, planning, and control, we first need to answer two very basic questions:

**What is a robot?**

And:

**What is robotics?**

At first, these questions may appear simple. Most people already have some image of a robot in their mind. Some may imagine an industrial robot arm. Some may think about humanoid robots. Others may think about autonomous vehicles, drones, robotic vacuum cleaners, surgical robots, warehouse robots, or even fictional robots from movies.

But from an engineering point of view, we need a more precise understanding.

A robot is not simply a machine that moves.

A washing machine moves internally, but we do not normally call it a robot.

A CNC machine has several controlled axes and can execute programmed motion. It shares many technologies with robotics, but its function and architecture are generally more specialized.

A modern robot usually combines several capabilities.

Please look at this expression:

$$
\boxed{
\text{Robot}
=
\text{Mechanism}
+
\text{Actuation}
+
\text{Sensing}
+
\text{Control}
+
\text{Computation}
}
$$

This simple expression already gives us a first picture of robotics.

A robot has a physical structure.

It needs actuators to move.

It uses sensors to observe itself or its environment.

It needs a control system to regulate motion.

And increasingly, it uses computation and software to make decisions.

During this course, we will study each of these components systematically.

Our course will answer several basic engineering questions.

First:

**How is a robot physically constructed?**

That will be Chapter 2.

Second:

**How can we mathematically describe its position and motion?**

That will be Chapter 3.

Third:

**How can a robot decide where to move?**

That will be Chapter 4.

Fourth:

**How can we force the actual robot to follow the desired motion?**

That will be Chapter 5.

Finally:

**How can all these ideas be implemented in a real robotic system?**

That will be Chapter 6.

So today's lecture is important because it gives you the overall map of the entire course.

By the end of today's lecture, you should understand:

1. what we mean by robot and robotics;
2. the major characteristics of robotic systems;
3. the main types of robots;
4. the historical development of robotics;
5. why robotics became an important engineering discipline;
6. how modern robotics developed from mechanics, control, computing, and artificial intelligence.

---

## 5–12 min — What Is a Robot?

Let us begin with the definition.

There is no single definition that perfectly includes every robot.

However, for this course, we can use the following engineering definition:

A robot is a programmable physical system that can sense, process information, and act upon its environment in order to perform a task.

Let us examine this definition carefully.

The first important word is **programmable**.

A robot's behavior can normally be modified without completely redesigning the physical machine.

For example, an industrial robot can perform welding today and perhaps perform handling tomorrow, provided that the necessary end effector and software are changed.

The second important word is **physical**.

A robot is not only software.

It interacts with the physical world.

The third important concept is **sensing**.

Modern robots usually measure something.

They may measure:

- joint angle;
- joint velocity;
- motor current;
- force;
- distance;
- acceleration;
- images;
- temperature;
- pressure;
- object location.

The fourth concept is **action**.

A robot changes the physical world.

It may move an object, weld a part, paint a surface, walk, fly, inspect a pipeline, or assist a surgeon.

So we can simplify this further:

$$
\boxed{
\text{Sense}
\rightarrow
\text{Think}
\rightarrow
\text{Act}
}
$$

This is one of the most useful conceptual models in robotics.

Let us consider an example.

Suppose an industrial robot must pick up a component moving on a conveyor.

The camera observes the component.

That is sensing.

The computer determines its position.

That is perception and computation.

The planner determines how the robot should reach the part.

That is planning.

The controller commands the joints.

That is control.

The motors move.

That is actuation.

The gripper closes around the component.

That is physical interaction.

So even a simple pick-and-place operation involves many parts of robotics.

Let me ask you a question:

**Is an automatic door a robot?**

Think for a moment.

It has a sensor.

It has a controller.

It has an actuator.

It reacts to the environment.

So in a very broad sense, it has robotic characteristics.

However, in engineering practice, we normally reserve the term robot for systems with more general programmability, flexibility, or motion capability.

Now consider another example.

**Is a CNC machining center a robot?**

Technically, it has servo axes, feedback, programming, and coordinated motion.

Many technologies are almost identical to robotics.

But a CNC machine is generally classified as a machine tool because its task and mechanical architecture are strongly specialized.

This shows that the boundary between robotics, automation, and mechatronics is not always sharp.

---

## 12–18 min — What Is Robotics?

Now let us define robotics.

Robotics is the interdisciplinary science and engineering of robot design, analysis, construction, programming, sensing, planning, and control.

Robotics is not a single branch of engineering.

It combines many disciplines.

$$
\boxed{
\text{Robotics}
=
\text{Mechanical Engineering}
+
\text{Electrical Engineering}
+
\text{Control}
+
\text{Computer Science}
+
\text{AI}
}
$$

Mechanical engineering provides:

- mechanisms;
- machine elements;
- structural analysis;
- dynamics;
- materials;
- transmissions.

Electrical engineering provides:

- motors;
- drives;
- power electronics;
- sensors;
- embedded systems.

Control engineering provides:

- feedback;
- stability;
- servo control;
- trajectory tracking.

Computer science provides:

- programming;
- algorithms;
- operating systems;
- communication;
- data processing.

Artificial intelligence contributes:

- perception;
- learning;
- reasoning;
- task planning;
- decision-making.

Therefore, robotics is naturally interdisciplinary.

This is one reason why students sometimes find robotics difficult.

You cannot understand robotics only through mechanics.

You cannot understand it only through programming.

And you cannot understand it only through control theory.

You must connect all of them.

This course is designed to make those connections.

---

## 18–25 min — Basic Architecture of a Robot

Let us now examine the general structure of a robotic system.

A simplified robot architecture is:

$$
\boxed{
\text{Environment}
\rightarrow
\text{Sensors}
\rightarrow
\text{Controller}
\rightarrow
\text{Actuators}
\rightarrow
\text{Robot Mechanism}
}
$$

There is also feedback.

The robot observes the result of its actions.

Therefore, a more correct diagram is a closed loop:

$$
r(t)
\rightarrow
\boxed{\text{Controller}}
\rightarrow
u(t)
\rightarrow
\boxed{\text{Robot}}
\rightarrow
y(t)
$$

with

$$
e(t)=r(t)-y(t)
$$

where

- $r(t)$ is the desired value;
- $y(t)$ is the measured actual value;
- $e(t)$ is the error;
- $u(t)$ is the control input.

For example, suppose we command a joint to rotate to 30 degrees.

Then

$$
q_d=30^\circ
$$

If the encoder reports

$$
q=28^\circ
$$

the position error is

$$
e=q_d-q=2^\circ
$$

The controller uses this error to generate motor torque.

This very simple idea is the foundation of servo control.

Later, in Chapter 5, we will study this mathematically.

Now let us identify the major parts of the robot.

### Mechanical structure

The robot mechanism contains:

- links;
- joints;
- frames;
- bearings;
- transmissions;
- end effectors.

For a robot with $n$ joints, we often define the joint vector

$$
q=
\begin{bmatrix}
q_1&q_2&\cdots&q_n
\end{bmatrix}^{T}
$$

This vector tells us the configuration of the robot.

### Actuators

Actuators create motion.

Examples include:

- electric motors;
- hydraulic actuators;
- pneumatic actuators.

Modern industrial robots usually use electric servo motors.

Why?

Because they provide:

- precise position control;
- high efficiency;
- good controllability;
- relatively easy maintenance.

### Sensors

Sensors tell us what is happening.

We normally divide them into two groups.

Internal sensors measure the robot itself.

Examples include:

- encoders;
- motor current sensors;
- torque sensors;
- temperature sensors;
- accelerometers.

External sensors observe the environment.

Examples include:

- cameras;
- LiDAR;
- radar;
- ultrasonic sensors;
- force sensors;
- tactile sensors.

### Controller

The controller processes information and generates commands.

Its functions may include:

- servo control;
- trajectory generation;
- motion planning;
- communication;
- fault detection;
- safety control.

### End effector

The end effector is the tool attached to the robot.

Examples include:

- gripper;
- welding gun;
- spray gun;
- screwdriver;
- polishing tool;
- surgical tool.

A robot without an appropriate end effector may have no useful function.

---

## 25–34 min — Classification of Robots

Now let us classify robots.

There are many classification methods.

The first is according to mechanical structure.

### Cartesian robot

A Cartesian robot normally uses three prismatic joints.

We can represent the joint sequence as

$$
PPP
$$

where $P$ means prismatic joint.

The workspace is approximately rectangular.

Advantages include:

- simple kinematics;
- high stiffness;
- good accuracy.

Examples include:

- gantry robots;
- material handling systems;
- 3D printers.

### Cylindrical robot

A cylindrical robot may use an arrangement such as

$$
RPP
$$

where $R$ means revolute joint.

Its workspace is approximately cylindrical.

### Spherical or polar robot

A typical arrangement may be

$$
RRP
$$

Its workspace has a spherical character.

### SCARA robot

SCARA means:

**Selective Compliance Assembly Robot Arm.**

It is especially useful for high-speed assembly and pick-and-place operations.

SCARA robots are widely used in electronics and small-part assembly.

### Articulated robot

The articulated robot is probably the robot you most commonly see in factories.

A typical six-axis robot may be represented as

$$
RRRRRR
$$

This type has a structure somewhat similar to the human arm.

Six-axis robots are used for:

- welding;
- painting;
- machine tending;
- assembly;
- polishing;
- handling.

### Parallel robot

A parallel robot uses several kinematic chains simultaneously supporting the moving platform.

Examples include:

- Delta robots;
- Stewart platforms.

Parallel robots can have:

- high stiffness;
- low moving mass;
- very high acceleration.

The Delta robot, for example, is widely used for high-speed food and package handling.

---

## 34–40 min — Mobile, Legged, Aerial, and Other Robots

Robotics is much broader than industrial manipulators.

We also have mobile robots.

A mobile robot changes its position in the environment.

Mobile robots may use:

- wheels;
- tracks;
- legs.

A wheeled robot may have differential drive.

If the left and right wheel velocities are different, the robot turns.

Later, in advanced mobile robotics, we often model robot pose as

$$
x=
\begin{bmatrix}
x\\
y\\
\theta
\end{bmatrix}
$$

where $x$ and $y$ describe position and $\theta$ describes orientation.

Legged robots include:

- biped robots;
- quadrupeds;
- hexapods.

They are useful in irregular terrain but create difficult problems involving balance and dynamic control.

Aerial robots include:

- quadrotors;
- fixed-wing autonomous aircraft;
- hybrid systems.

Underwater robots include:

- ROVs;
- AUVs.

So the word "robot" today describes a huge family of machines.

---

## 40–45 min — Robot Performance Terms

Before discussing history, let us introduce some basic robot terminology.

### Degrees of Freedom

The number of independent variables required to describe robot configuration is called the number of degrees of freedom.

A rigid body in three-dimensional space generally has six degrees of freedom:

$$
3\text{ translational}+3\text{ rotational}
$$

These are often represented as

$$
x,\ y,\ z,\ \phi,\ \theta,\ \psi
$$

For a six-axis industrial robot, the six joints are designed to control a general position and orientation of the end effector.

### Workspace

The workspace is the set of points or poses that the robot can reach.

We may distinguish:

- reachable workspace;
- dexterous workspace.

The reachable workspace includes positions that can be reached in at least one orientation.

The dexterous workspace includes positions where the end effector can achieve a required range of orientations.

### Accuracy

Accuracy tells us how close the actual position is to the desired position.

$$
e=x_d-x_a
$$

### Repeatability

Repeatability tells us how closely the robot returns to the same point repeatedly.

This is important.

A robot can have good repeatability but imperfect absolute accuracy.

Imagine that we command the same point ten times and the robot repeatedly stops at almost the same place, but that place is 1 millimeter away from the theoretical position.

The repeatability may be excellent.

The accuracy is not.

Industrial robot manufacturers often emphasize repeatability because repetitive manufacturing tasks depend strongly on it.

### Payload

Payload is the maximum load the robot can manipulate under specified operating conditions.

Payload is not determined only by motor strength.

It also depends on:

- reach;
- torque;
- joint loading;
- acceleration;
- structural strength.

---

## 45–49 min — Why Do We Use Robots?

Why do engineers use robots?

There are several major reasons.

First, productivity.

Robots can work repeatedly with short cycle times.

Second, repeatability.

Robots can repeat programmed motions very consistently.

Third, safety.

Robots can perform tasks that are:

- hot;
- toxic;
- radioactive;
- explosive;
- physically dangerous.

Fourth, quality.

Consistent motion can improve process quality.

Fifth, flexibility.

A programmable robot can often be reconfigured for new tasks more easily than fixed automation.

Traditionally, robot applications were often described by the three Ds:

$$
\boxed{
\text{Dirty}
+
\text{Dangerous}
+
\text{Dull}
}
$$

Today, we can add more:

- delicate;
- difficult;
- highly precise.

For example, surgical robotics is not used because the task is dirty or dull.

It is used because the task requires controlled, precise interaction.

---

## 49–54 min — Historical Origins of Robotics

Now let us move to the history of robotics.

The idea of artificial machines that imitate life is very old.

Long before electronic computers existed, engineers and inventors created mechanical automata.

These included:

- moving figures;
- water-driven mechanisms;
- mechanical clocks;
- automatic musical devices.

These early machines were not robots in the modern engineering sense.

They did not have digital controllers or sophisticated sensors.

But they introduced an important idea:

**A machine can perform an apparently purposeful sequence of actions automatically.**

Later, during the Industrial Revolution, mechanical automation developed rapidly.

Factories introduced machines controlled by:

- cams;
- gears;
- linkages;
- governors.

One famous development was the Jacquard loom.

It used punched cards to control weaving patterns.

Why is that historically important?

Because it demonstrated that machine behavior could be changed by stored instructions.

This idea is very close to programming.

So one important historical path is:

$$
\boxed{
\text{Mechanical Automation}
\rightarrow
\text{Programmable Automation}
\rightarrow
\text{Robotics}
}
$$

---

## 54–57 min — Origin of the Word Robot

The word **robot** became widely known from Karel Čapek's 1920 play *R.U.R.*, meaning *Rossum's Universal Robots*.

The term was associated with the Czech word related to labor or forced work.

The robots in the play were not exactly mechanical robots like modern industrial machines, but the word became popular as a term for artificial workers.

This is important because, from the beginning, the idea of a robot was connected to the concept of carrying out human work automatically.

The term **robotics** later became popular through the science-fiction writer Isaac Asimov.

Asimov also introduced the well-known fictional Three Laws of Robotics.

These laws are not engineering equations, but they became culturally influential in discussions about robots and humans.

---

## 57–61 min — Servo Control and Numerical Control

The real technical foundations of modern robotics came from several engineering fields.

One was feedback control.

A robot must move to desired positions accurately.

This requires servo systems.

The fundamental idea is:

$$
e(t)=r(t)-y(t)
$$

and then the controller produces an input based on that error.

For example,

$$
u(t)=K e(t)
$$

This is the simplest proportional control idea.

The development of servo control during the twentieth century was crucial for robotics.

Another major development was numerical control.

NC machine tools demonstrated that machine motion could be programmed numerically.

The desired axis motion could be specified as

$$
q_d(t)
$$

and servo systems could make the machine follow the command.

Robotics inherited many technologies from machine tools:

- precision bearings;
- ball screws;
- servo motors;
- encoders;
- motion controllers;
- trajectory interpolation.

---

## 61–65 min — Birth of the Industrial Robot

The modern industrial robot emerged in the middle of the twentieth century.

George Devol developed concepts for programmable material-handling machines.

Joseph Engelberger worked to commercialize industrial robots.

One historically important early industrial robot was the **Unimate**.

It was used for industrial handling tasks, including operations associated with die casting.

Why was this important?

Because it demonstrated that a programmable manipulator could perform repetitive industrial tasks reliably.

Early industrial robots were quite different from modern ones.

Many used hydraulic actuators.

They had limited sensing.

They often performed point-to-point motion.

The basic idea was:

$$
\boxed{
\text{Teach}
\rightarrow
\text{Store}
\rightarrow
\text{Repeat}
}
$$

An operator taught the robot several points.

The robot stored them.

Then it repeated the sequence.

This teach-and-repeat concept is still used in industry today.

---

## 65–67 min — Evolution Toward Modern Robotics

Over time, robots became much more capable.

We can describe the development in several stages.

### First stage: fixed automation

The machine performed predetermined repetitive operations.

### Second stage: programmable robots

Robots could be taught different positions and sequences.

### Third stage: sensor-based robots

Vision, force sensing, and other sensors allowed robots to respond to changes.

### Fourth stage: autonomous robots

Robots gained capabilities such as:

- localization;
- mapping;
- path planning;
- decision-making.

### Current stage: intelligent robotics

Modern robots increasingly combine:

- machine vision;
- deep learning;
- natural-language interfaces;
- advanced planning;
- multimodal sensing;
- human-robot collaboration.

The general architecture has therefore evolved from

$$
\text{Program}
\rightarrow
\text{Motion}
$$

to

$$
\boxed{
\text{Sense}
\rightarrow
\text{Perceive}
\rightarrow
\text{Plan}
\rightarrow
\text{Control}
\rightarrow
\text{Act}
}
$$

---

## 67–69 min — Connecting the History to the Course

Now I want to connect today's lecture to the rest of the semester.

Suppose we have a six-axis robot performing pick-and-place.

First, the robot needs a mechanism.

That is Chapter 2.

Second, we need to describe where the robot hand is located.

That requires coordinate systems and transformations.

That is Chapter 3.

The forward kinematics can be written symbolically as

$$
x=f(q)
$$

where $q$ represents the joint variables and $x$ represents the end-effector pose.

The inverse problem is

$$
q=f^{-1}(x)
$$

Then we must generate a safe route to the target.

That is Chapter 4.

Finally, the motors must follow the desired trajectory.

That is Chapter 5.

A typical dynamic model is

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
$$

We will study this equation carefully later.

Then, in Chapter 6, we will examine how sensors, processors, drives, communication, software, and mechanical hardware are integrated into a complete robot.

So the entire course can be summarized by six questions:

$$
\boxed{
\begin{array}{ll}
\text{Chapter 1:} & \text{What is a robot?}\\
\text{Chapter 2:} & \text{How is it constructed?}\\
\text{Chapter 3:} & \text{How does it move mathematically?}\\
\text{Chapter 4:} & \text{How should it move?}\\
\text{Chapter 5:} & \text{How do we control the motion?}\\
\text{Chapter 6:} & \text{How do we build the complete system?}
\end{array}
}
$$

---

## 69–70 min — Summary and Closing Questions

Let us finish today's lecture with the main points.

First, a robot is a programmable physical system that senses, processes information, and acts.

Second, robotics is an interdisciplinary field combining mechanics, electronics, control, computing, sensing, and artificial intelligence.

Third, robots can be classified in many ways:

- Cartesian;
- cylindrical;
- SCARA;
- articulated;
- parallel;
- mobile;
- legged;
- aerial;
- underwater.

Fourth, the development of robotics came from several historical streams:

$$
\boxed{
\text{Automation}
+
\text{Servo Control}
+
\text{Numerical Control}
+
\text{Computing}
+
\text{AI}
}
$$

Fifth, the key concept of a modern robot is the feedback interaction between perception and action.

The simplest model is:

$$
\boxed{
\text{Sense}
\rightarrow
\text{Think}
\rightarrow
\text{Act}
}
$$

Before the next class, I want you to consider the following questions:

1. What characteristics distinguish a robot from an ordinary automatic machine?
2. Why is feedback important in robotics?
3. What is the difference between accuracy and repeatability?
4. Why did servo technology play such an important role in the development of robotics?
5. Why are modern robots considered interdisciplinary systems?
6. What are the major differences between an industrial manipulator and an autonomous mobile robot?
7. Which technologies do you think will have the greatest influence on the next generation of robots?

In the next section, **1-2 Architecture of Robots and Robotics**, we will move from the general concept of robots to the internal architecture of a complete robotic system.

We will examine how the mechanism, actuators, sensors, controller, communication system, power system, software, perception system, planning system, and safety system are connected.

## Prompt:
9/26/2026, 1:46:25 AM

next sectin

## Response:
9/26/2026, 1:46:27 AM

# Section 1-2. Architecture of Robots and Robotics

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous section, we discussed the **overview and history of robots and robotics**.

We defined a robot as a programmable physical system that can sense, process information, and act on the environment.

Today, we will go one step deeper.

Our topic is:

**The Architecture of Robots and Robotics.**

When we say "architecture," we mean the overall organization of the robot system.

A robot is not only a mechanical arm.

It is a complete system made of many subsystems.

A useful first expression is:

$$
\boxed{
\text{Robot System}
=
\text{Mechanical System}
+
\text{Actuation System}
+
\text{Sensing System}
+
\text{Control System}
+
\text{Computation System}
+
\text{Software System}
}
$$

For more advanced robots, we should also include:

$$
\boxed{
\text{Perception}
+
\text{Planning}
+
\text{Communication}
+
\text{Safety}
}
$$

Today, we will study how these subsystems are organized and how information flows through the robot.

By the end of this lecture, you should be able to:

1. explain the layered architecture of a robot;
2. identify the major hardware and software subsystems;
3. describe the information flow from sensing to action;
4. distinguish low-level, middle-level, and high-level control;
5. explain centralized, distributed, and hierarchical architectures;
6. understand the relationship between robot hardware and robot software;
7. explain how modern intelligent robots integrate perception, planning, and control.

---

## 5–12 min — The Robot as a System

Let us begin with a simple question.

What is the minimum structure required for a useful robot?

At the most basic level, a robot must have:

- a body;
- a way to move;
- a way to sense;
- a way to compute;
- a way to control.

This gives the following architecture:

$$
\boxed{
\text{Sensors}
\rightarrow
\text{Controller}
\rightarrow
\text{Actuators}
\rightarrow
\text{Mechanism}
}
$$

But this is not enough.

The robot mechanism changes the world, and the sensors measure the result.

Therefore, the system forms a closed loop:

$$
\boxed{
\text{Environment}
\rightarrow
\text{Sensors}
\rightarrow
\text{Controller}
\rightarrow
\text{Actuators}
\rightarrow
\text{Robot}
\rightarrow
\text{Environment}
}
$$

This feedback loop is one of the central ideas in robotics.

A robot is therefore not simply an automatic machine.

It is a **closed-loop physical information system**.

Let us express the concept mathematically.

Suppose the desired output is

$$
r(t)
$$

and the actual output is

$$
y(t)
$$

Then the error is

$$
e(t)=r(t)-y(t)
$$

The controller computes a command

$$
u(t)=C(e(t))
$$

where $C$ represents the control law.

The robot then responds according to its dynamics:

$$
\dot{x}=f(x,u)
$$

The sensors measure the state again, and the cycle repeats.

So robotics continuously connects:

$$
\boxed{
\text{Measurement}
\rightarrow
\text{Computation}
\rightarrow
\text{Action}
}
$$

---

## 12–18 min — Functional Architecture of a Robot

Now let us discuss robot architecture from a functional point of view.

A modern robot can be divided into several functional layers.

A useful architecture is:

$$
\boxed{
\text{Task Layer}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Planning Layer}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Motion Generation Layer}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Control Layer}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Actuator Layer}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Mechanical Layer}
}
$$

At the same time, information from sensors moves upward.

So robot architecture contains two main flows.

The first is the **command flow**, from high level to low level.

The second is the **feedback flow**, from low level to high level.

The command flow can be written as:

$$
\text{Task}
\rightarrow
\text{Plan}
\rightarrow
\text{Trajectory}
\rightarrow
\text{Control}
\rightarrow
\text{Actuation}
$$

The feedback flow is:

$$
\text{Environment}
\rightarrow
\text{Sensors}
\rightarrow
\text{State Estimation}
\rightarrow
\text{Perception}
\rightarrow
\text{Planning}
$$

This two-way information flow is fundamental.

---

## 18–25 min — Mechanical Architecture

Let us now consider the first major subsystem: the mechanical architecture.

The mechanical system is the physical body of the robot.

For a manipulator, it contains:

- base;
- links;
- joints;
- wrist;
- end effector.

The joints can be:

- revolute;
- prismatic;
- spherical;
- helical;
- planar;
- cylindrical.

In most industrial robots, revolute and prismatic joints dominate.

We often describe the joint configuration by

$$
q=
\begin{bmatrix}
q_1&q_2&\cdots&q_n
\end{bmatrix}^{T}
$$

For a revolute joint,

$$
q_i=\theta_i
$$

and for a prismatic joint,

$$
q_i=d_i
$$

The mechanical architecture determines several important robot characteristics:

- workspace;
- stiffness;
- payload;
- speed;
- dexterity;
- singularities;
- dynamic behavior.

For example, a Cartesian robot has very simple kinematics, while a six-axis articulated robot provides much greater dexterity.

The mechanical architecture therefore strongly influences the mathematical model.

---

## 25–31 min — Actuation Architecture

The second major subsystem is actuation.

Actuators convert energy into mechanical motion.

The most common types are:

1. electric;
2. hydraulic;
3. pneumatic.

Let us compare them.

### Electric actuation

Electric actuators are widely used in modern robotics.

Typical examples are:

- AC servo motors;
- brushless DC motors;
- direct-drive motors;
- stepper motors.

Advantages include:

- good precision;
- high controllability;
- easy integration;
- relatively high efficiency;
- clean operation.

### Hydraulic actuation

Hydraulic actuators can generate very large forces.

Advantages:

- high power density;
- high force;
- good performance for heavy-duty systems.

Disadvantages:

- leakage;
- maintenance;
- hydraulic power unit;
- more complex fluid system.

### Pneumatic actuation

Pneumatic systems are simple and inexpensive.

They are widely used for:

- grippers;
- simple pick-and-place;
- clamping.

But precise servo control is more difficult because air is compressible.

---

## 31–36 min — Transmission Architecture

The motor does not always drive the joint directly.

Often, a transmission system is used.

Typical transmission components include:

- gears;
- planetary gearboxes;
- harmonic drives;
- cycloidal reducers;
- belts;
- chains;
- ball screws;
- cable drives.

Why do we use a gearbox?

Suppose a motor produces torque

$$
\tau_m
$$

and the gear ratio is

$$
N
$$

Then ideally, the output torque is approximately

$$
\tau_o=N\tau_m
$$

while output speed is reduced approximately by

$$
\omega_o=\frac{\omega_m}{N}
$$

So gear reduction increases torque and reduces speed.

But transmissions introduce problems.

These include:

- backlash;
- friction;
- compliance;
- wear;
- hysteresis.

These effects become important in high-precision robot design.

---

## 36–42 min — Sensor Architecture

Now let us discuss sensors.

A robot without sensing cannot know its state accurately.

We divide robot sensors into two main classes.

### Proprioceptive sensors

These measure the internal state of the robot.

Examples:

- encoders;
- resolvers;
- motor current sensors;
- joint torque sensors;
- IMUs;
- temperature sensors.

The most common measurement is joint position.

For example:

$$
q_i(t)
$$

From position, we can estimate velocity:

$$
\dot q_i(t)
$$

and acceleration:

$$
\ddot q_i(t)
$$

### Exteroceptive sensors

These measure the environment.

Examples include:

- camera;
- stereo camera;
- depth camera;
- LiDAR;
- radar;
- ultrasonic sensor;
- tactile sensor;
- force/torque sensor.

These sensors help answer questions such as:

- Where is the object?
- Is there an obstacle?
- What is the contact force?
- What does the environment look like?

---

## 42–47 min — Perception Architecture

Sensing and perception are not the same.

This is very important.

A sensor produces raw data.

Perception extracts useful information from that data.

For example, a camera produces an image:

$$
I(u,v)
$$

But the robot needs to know:

- what objects are present;
- where they are;
- what orientation they have.

So perception may estimate an object pose:

$$
{}^{W}T_{O}
$$

This is the transformation from the object frame to the world frame.

Perception includes tasks such as:

- object detection;
- segmentation;
- localization;
- pose estimation;
- mapping;
- scene understanding.

So we can write:

$$
\boxed{
\text{Sensor Data}
\rightarrow
\text{Perception}
\rightarrow
\text{State Information}
}
$$

For a mobile robot, one of the most important perception problems is localization.

The robot must answer:

$$
\boxed{
\text{Where am I?}
}
$$

---

## 47–52 min — Planning Architecture

Once the robot understands its state and environment, it must decide what to do.

This is the role of planning.

Planning can be divided into several levels.

### Task planning

Task planning answers:

**What sequence of actions should the robot perform?**

For example:

1. approach object;
2. grasp object;
3. lift object;
4. move to destination;
5. release object.

### Path planning

Path planning answers:

**What geometric route should the robot follow?**

A path can be represented as

$$
q(s)
$$

where $s$ is a path parameter.

### Trajectory planning

Trajectory planning adds time.

A trajectory is

$$
q(t)
$$

and includes:

$$
q(t),\quad \dot q(t),\quad \ddot q(t)
$$

These quantities are required for control.

So the planning architecture can be represented as:

$$
\boxed{
\text{Task Planning}
\rightarrow
\text{Path Planning}
\rightarrow
\text{Trajectory Planning}
}
$$

We will study these in detail in Chapter 4.

---

## 52–57 min — Control Architecture

The control system converts the desired trajectory into actuator commands.

Suppose the desired joint trajectory is

$$
q_d(t)
$$

The actual joint state is

$$
q(t)
$$

The position error is

$$
e(t)=q_d(t)-q(t)
$$

A simple joint controller may use

$$
\tau=K_p e+K_d\dot e
$$

This is a proportional-derivative, or PD, controller.

A more advanced controller may compensate for robot dynamics:

$$
\tau=
M(q)\ddot q_d
+
C(q,\dot q)\dot q
+
g(q)
+
K_p e
+
K_d\dot e
$$

This is related to inverse dynamics control, which we will study later.

The control architecture is usually hierarchical.

We may have:

- current control;
- torque control;
- velocity control;
- position control;
- motion control;
- task control.

So the hierarchy may be:

$$
\boxed{
\text{Task Control}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Position / Motion Control}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Velocity Control}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Current / Torque Control}
}
$$

The lower layers run faster than the higher layers.

For example, current control may operate at very high frequency, while task planning may operate much more slowly.

---

## 57–61 min — Computer and Communication Architecture

Modern robots usually contain multiple processors.

Possible computing elements include:

- microcontrollers;
- DSPs;
- PLCs;
- industrial PCs;
- GPUs;
- embedded computers.

The computing architecture may be centralized or distributed.

### Centralized architecture

One main computer performs most calculations.

Advantages:

- simple organization;
- easier global coordination.

Disadvantages:

- single point of failure;
- computational bottleneck;
- communication delays.

### Distributed architecture

Different processors perform different tasks.

For example:

- motor drives handle low-level control;
- a motion controller handles joint coordination;
- an industrial PC handles vision and planning.

This is very common in modern robots.

Communication networks may include:

- CAN;
- EtherCAT;
- Ethernet;
- PROFINET;
- EtherNet/IP;
- serial communication.

Real-time communication is important because robot control depends on predictable timing.

---

## 61–64 min — Software Architecture

Robot software can also be organized into layers.

A useful software stack is:

$$
\boxed{
\text{Application}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Task Planning}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Motion Planning}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Robot Control}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Device Drivers}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Hardware}
}
$$

At the lowest level, device drivers communicate with sensors and actuators.

At higher levels, software handles planning and behavior.

This layered approach improves modularity.

If the camera changes, we should not need to redesign the entire robot control system.

If the motor drive changes, the task planner should ideally remain unchanged.

This is one reason why abstraction is important in robotics.

---

## 64–66 min — Hierarchical, Reactive, and Hybrid Architectures

There are several general ways to organize robot intelligence.

### Hierarchical architecture

In a hierarchical architecture, high-level decisions are decomposed into lower-level commands.

For example:

$$
\text{Mission}
\rightarrow
\text{Task}
\rightarrow
\text{Motion}
\rightarrow
\text{Control}
$$

This architecture is structured and easy to understand.

However, it may react slowly to unexpected events.

### Reactive architecture

Reactive systems connect sensing directly to action.

For example:

$$
\text{Obstacle Detected}
\rightarrow
\text{Turn Away}
$$

Advantages include:

- fast response;
- simplicity.

Disadvantages include:

- limited long-term planning.

### Hybrid architecture

Modern robots often combine both.

High-level planning is hierarchical.

Low-level response is reactive.

This gives both:

- planning capability;
- fast response.

---

## 66–68 min — Safety Architecture

Safety is a fundamental part of robot architecture.

A robot should not only perform tasks correctly.

It must also respond correctly to failures.

Safety functions may include:

- emergency stop;
- limit switches;
- safety-rated monitored stop;
- collision detection;
- speed limitation;
- torque limitation;
- workspace limitation;
- protective sensing.

For collaborative robots, safety becomes even more important because humans may be close to the robot.

We can think of robot safety as another layer:

$$
\boxed{
\text{Safety Supervision}
}
$$

operating across the entire system.

Safety does not belong only to the controller.

It affects:

- mechanism;
- sensors;
- drives;
- software;
- workspace design.

---

## 68–69 min — Example: Complete Architecture of a Pick-and-Place Robot

Let us now combine everything.

Suppose we have a six-axis robot that picks components from a conveyor.

First, a camera observes the part.

$$
\text{Camera}
\rightarrow
\text{Image}
$$

The perception system estimates the object pose:

$$
{}^WT_O
$$

The planner chooses a grasp.

Then the inverse kinematics computes desired joint angles:

$$
q_d=f^{-1}(x_d)
$$

Trajectory planning generates:

$$
q_d(t),\quad \dot q_d(t),\quad \ddot q_d(t)
$$

The controller computes motor commands:

$$
\tau(t)
$$

The motor drives generate current.

The motors produce torque.

The transmission moves the joints.

The robot moves the gripper.

The gripper contacts the object.

Force and position sensors return feedback.

This complete loop is:

$$
\boxed{
\text{Sense}
\rightarrow
\text{Perceive}
\rightarrow
\text{Plan}
\rightarrow
\text{Control}
\rightarrow
\text{Act}
\rightarrow
\text{Sense Again}
}
$$

This is the architecture of a modern robotic system.

---

## 69–70 min — Summary and Review

Let us summarize today's lecture.

A robot is a complex integrated system.

The main subsystems are:

- mechanical structure;
- actuators;
- transmissions;
- sensors;
- perception;
- planning;
- control;
- computation;
- software;
- communication;
- safety.

The fundamental information flow is:

$$
\boxed{
\text{Sense}
\rightarrow
\text{Perceive}
\rightarrow
\text{Plan}
\rightarrow
\text{Control}
\rightarrow
\text{Act}
}
$$

The robot architecture is usually hierarchical.

At the highest level, we have task planning.

At the lowest level, we have motor current and torque control.

Between them are motion planning, trajectory generation, and servo control.

The important idea to remember is this:

$$
\boxed{
\text{A robot is not one machine component. It is an integrated system of interacting subsystems.}
}
$$

Before the next lecture, think about these questions:

1. What is the difference between sensing and perception?
2. Why is robot control usually hierarchical?
3. What is the difference between centralized and distributed robot architecture?
4. Why are low-level controllers normally executed faster than high-level planning algorithms?
5. What are the advantages of modular robot software?
6. Why is safety considered a system-level function?
7. What is the difference between reactive and hierarchical robot architecture?
8. In a six-axis industrial robot, which subsystems belong to hardware and which belong to software?

In the next section, **2-1 Overview of Robot Mechanisms**, we will begin Chapter 2 and focus on the physical structure of robots: links, joints, degrees of freedom, kinematic chains, serial mechanisms, parallel mechanisms, and the main structural configurations used in robotics.

## Prompt:
9/26/2026, 2:05:30 AM

next sectino

## Response:
9/26/2026, 2:05:31 AM

# Section 2-1. Overview of Robot Mechanisms

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In Chapter 1, we discussed what a robot is and how a complete robotic system is organized.

Today, we begin Chapter 2:

**Robot Mechanism.**

Our first section is:

**2-1. Overview of Robot Mechanisms.**

The mechanism is the physical foundation of a robot.

Even the most advanced control algorithm cannot compensate for a badly designed mechanism.

A robot mechanism determines:

- how the robot moves;
- what workspace it can reach;
- how many degrees of freedom it has;
- how much load it can carry;
- how stiff and accurate it can be;
- how fast it can move;
- where singularities may occur;
- and what type of control will be required.

So, in very simple terms:

$$
\boxed{
\text{Robot Motion}
=
\text{Mechanism}
+
\text{Actuation}
+
\text{Control}
}
$$

Today, we will focus mainly on the **mechanism**.

By the end of this lecture, you should understand:

1. what a robot mechanism is;
2. the meaning of links and joints;
3. the meaning of degrees of freedom;
4. serial and parallel kinematic chains;
5. open-chain and closed-chain mechanisms;
6. major robot configurations;
7. workspace and dexterity;
8. mobility and constraint;
9. the relationship between mechanism design and robot performance.

---

## 5–12 min — What Is a Mechanism?

Let us start with a basic definition.

A **mechanism** is a system of rigid or semi-rigid bodies connected by joints so that controlled relative motion can occur.

In robotics, these rigid bodies are usually called **links**.

The connections between them are called **joints**.

So a robot mechanism is essentially:

$$
\boxed{
\text{Robot Mechanism}
=
\text{Links}
+
\text{Joints}
}
$$

For example, consider the human arm.

The upper arm is one link.

The forearm is another link.

The elbow is a joint.

The wrist is another joint.

Similarly, a robot manipulator consists of links connected by revolute or prismatic joints.

A simple two-link planar arm may be drawn as:

$$
\text{Base}
\rightarrow
\text{Joint 1}
\rightarrow
\text{Link 1}
\rightarrow
\text{Joint 2}
\rightarrow
\text{Link 2}
$$

The end of the last link carries the end effector.

The mechanism determines the geometric relationship between the joint variables and the end-effector position.

That relationship will later become robot kinematics.

---

## 12–18 min — Links and Joints

Let us now define links and joints more precisely.

A **link** is a rigid body that transfers motion and force.

In an ideal kinematic model, we assume links are rigid.

That means their shape does not change.

In reality, links deform under load.

But in introductory robotics, rigid-link assumptions are usually sufficient.

A **joint** allows relative motion between two links.

The two most important joints in robotics are:

- revolute joint;
- prismatic joint.

A revolute joint allows rotational motion.

We represent it as:

$$
R
$$

The joint variable is usually an angle:

$$
q_i=\theta_i
$$

A prismatic joint allows linear translation.

We represent it as:

$$
P
$$

The joint variable is usually displacement:

$$
q_i=d_i
$$

Therefore, robot structures can be represented by joint sequences.

For example:

$$
RRR
$$

means three revolute joints.

$$
PPP
$$

means three prismatic joints.

$$
RRP
$$

means two revolute and one prismatic joint.

This simple notation is very useful for classifying robot mechanisms.

---

## 18–25 min — Degrees of Freedom

Now let us discuss one of the most important concepts in robotics:

**Degrees of Freedom**, usually abbreviated DOF.

The number of degrees of freedom tells us how many independent coordinates are needed to completely describe the configuration of a mechanism.

For a single rigid body moving freely in three-dimensional space, there are six degrees of freedom.

Three are translational:

$$
x,\ y,\ z
$$

and three are rotational:

$$
\phi,\ \theta,\ \psi
$$

So:

$$
\boxed{
DOF=3\text{ translation}+3\text{ rotation}=6
}
$$

For a robot manipulator, each independent revolute or prismatic joint usually contributes one degree of freedom.

So for an $n$-joint serial robot:

$$
\boxed{
DOF=n
}
$$

provided the joints are independent.

For example, a six-axis industrial robot usually has:

$$
DOF=6
$$

This allows the end effector to control both position and orientation in three-dimensional space.

A three-axis Cartesian robot has:

$$
DOF=3
$$

and usually controls only position:

$$
x,\ y,\ z
$$

not arbitrary orientation.

---

## 25–31 min — Mobility and the Grübler-Kutzbach Criterion

For more complex mechanisms, especially closed-chain mechanisms, the number of degrees of freedom cannot always be counted simply by counting joints.

A commonly used mobility relation is the Grübler-Kutzbach criterion.

For a spatial mechanism:

$$
M
=
6(N-1-J)
+
\sum_{i=1}^{J} f_i
$$

where:

- $M$ is mobility;
- $N$ is the number of links including the base;
- $J$ is the number of joints;
- $f_i$ is the degree of freedom allowed by joint $i$.

For planar mechanisms, the corresponding equation is:

$$
M
=
3(N-1-J)
+
\sum_{i=1}^{J} f_i
$$

Let us take a simple planar four-bar mechanism.

Suppose:

$$
N=4
$$

including the ground link.

There are four revolute joints:

$$
J=4
$$

Each joint has one degree of freedom:

$$
f_i=1
$$

Then:

$$
M=3(4-1-4)+4
$$

$$
M=3(-1)+4=1
$$

So the four-bar mechanism has one degree of freedom.

This shows that closed-chain mechanisms behave differently from simple serial robots.

---

## 31–37 min — Kinematic Chains

A set of links connected by joints is called a **kinematic chain**.

There are two main types:

### Open kinematic chain

An open chain has no closed loop.

A serial robot is a typical example.

The structure is:

$$
\text{Base}
\rightarrow
J_1
\rightarrow
L_1
\rightarrow
J_2
\rightarrow
L_2
\rightarrow
\cdots
\rightarrow
\text{End Effector}
$$

Advantages of open chains include:

- large workspace;
- simple mechanical construction;
- easy access to many directions.

Disadvantages include:

- lower stiffness;
- accumulated positioning error;
- larger moving mass.

### Closed kinematic chain

A closed chain contains one or more loops.

Parallel robots are a common example.

Several kinematic chains connect the base to the moving platform.

Advantages include:

- high stiffness;
- high load capacity;
- low moving mass;
- high acceleration.

Disadvantages include:

- smaller workspace;
- more complex kinematics;
- more difficult singularity analysis.

So, broadly:

$$
\boxed{
\text{Serial Robot} \Rightarrow \text{Open Chain}
}
$$

$$
\boxed{
\text{Parallel Robot} \Rightarrow \text{Closed Chain}
}
$$

---

## 37–43 min — Serial Robot Mechanisms

Let us now consider serial robots in more detail.

A serial robot consists of a sequence of links and joints.

Each new joint adds motion to the previous structure.

The end-effector pose depends on all joint variables.

If the joint vector is

$$
q=
\begin{bmatrix}
q_1&q_2&\cdots&q_n
\end{bmatrix}^{T}
$$

then the end-effector pose is written as:

$$
x=f(q)
$$

This is the forward kinematic relation.

A serial robot has several advantages:

- large workspace;
- high dexterity;
- simple actuation;
- straightforward mechanical design.

But it also has weaknesses.

Because the links are arranged in a chain, any error at an early joint affects all following links.

Suppose joint 1 has a small angular error:

$$
\Delta q_1
$$

The end-effector error may be much larger, especially for a long arm.

This is why serial robots require:

- accurate joints;
- rigid links;
- low-backlash transmissions;
- good calibration.

---

## 43–48 min — Parallel Robot Mechanisms

Now let us compare serial robots with parallel robots.

A parallel robot has multiple kinematic chains connecting the base and the moving platform.

A well-known example is the Delta robot.

Another is the Stewart platform.

Because several chains support the moving platform simultaneously, parallel robots can achieve high stiffness.

The load is shared among several limbs.

This often gives:

- high acceleration;
- high repeatability;
- low moving inertia.

However, the workspace tends to be more limited.

Also, forward kinematics can be mathematically difficult.

In some parallel robots, inverse kinematics is easy but forward kinematics is difficult.

This is almost the opposite of many serial robots.

This is an important point.

For serial robots:

$$
\text{Forward kinematics} \quad \text{often easier}
$$

$$
\text{Inverse kinematics} \quad \text{often harder}
$$

For many parallel robots:

$$
\text{Inverse kinematics} \quad \text{often easier}
$$

$$
\text{Forward kinematics} \quad \text{often harder}
$$

---

## 48–54 min — Main Robot Configurations

Now let us review the major robot mechanism configurations.

### Cartesian robot

Joint structure:

$$
PPP
$$

The robot moves along three orthogonal linear axes.

Advantages:

- simple geometry;
- high stiffness;
- simple control;
- straightforward workspace.

The workspace is approximately rectangular.

### Cylindrical robot

A common configuration is:

$$
RPP
$$

The robot has one rotational and two translational motions.

The workspace is approximately cylindrical.

### Spherical robot

A common configuration is:

$$
RRP
$$

The workspace is approximately spherical.

### SCARA robot

SCARA typically uses two horizontal revolute joints and one vertical prismatic motion.

It is especially suitable for assembly.

It has selective compliance.

That means the robot is relatively compliant in the horizontal plane but stiff in the vertical direction.

### Articulated robot

A six-axis articulated robot commonly has:

$$
RRRRRR
$$

This structure provides high dexterity.

It can reach around obstacles and control arbitrary tool orientation within its reachable workspace.

### Delta robot

The Delta robot is a parallel robot.

Its main advantages are:

- very low moving mass;
- very high speed;
- high acceleration.

It is widely used in:

- food handling;
- packaging;
- sorting.

---

## 54–59 min — Workspace

One of the most important characteristics of a robot mechanism is its workspace.

The **workspace** is the set of positions or poses the robot can reach.

For a simple two-link planar robot with link lengths $L_1$ and $L_2$, the distance $r$ from the base to the end effector satisfies approximately:

$$
|L_1-L_2|
\leq
r
\leq
L_1+L_2
$$

The outer boundary is:

$$
r_{\max}=L_1+L_2
$$

The inner boundary is:

$$
r_{\min}=|L_1-L_2|
$$

So the link lengths directly determine the reachable workspace.

However, workspace is not only about position.

Orientation is also important.

We therefore distinguish:

### Reachable workspace

The set of points the robot can reach in at least one orientation.

### Dexterous workspace

The set of points where the end effector can achieve a specified set of orientations.

The dexterous workspace is usually smaller.

This distinction becomes important in industrial cell design.

A point may be physically reachable, but the tool orientation required for welding or assembly may not be possible there.

---

## 59–63 min — Mechanism Performance

How do we evaluate a robot mechanism?

Several characteristics are important.

### Stiffness

Stiffness describes resistance to deformation.

Very roughly:

$$
k=\frac{F}{\delta}
$$

where:

- $F$ is force;
- $\delta$ is deformation.

Higher stiffness generally improves accuracy under load.

### Payload

Payload depends on:

- link strength;
- joint torque;
- transmission capacity;
- robot posture.

### Speed

Maximum speed depends on:

- actuator capability;
- transmission ratio;
- moving inertia.

### Acceleration

Acceleration is often more important than maximum speed in short-cycle applications.

A robot that must repeatedly move short distances benefits greatly from low inertia.

### Accuracy

Accuracy depends on:

- geometric errors;
- joint errors;
- structural deformation;
- backlash;
- calibration.

### Repeatability

Repeatability depends heavily on:

- transmission quality;
- bearing quality;
- servo performance;
- thermal stability.

---

## 63–66 min — Redundancy

Now let us introduce an important concept: **kinematic redundancy**.

A robot is redundant when it has more degrees of freedom than are strictly necessary for the task.

Suppose a task requires six degrees of freedom in Cartesian space.

A robot with seven joints has one redundant degree of freedom.

Mathematically:

$$
n>m
$$

where:

- $n$ is the number of robot joints;
- $m$ is the task-space dimension.

Why is redundancy useful?

Because the robot may accomplish the same end-effector pose with multiple joint configurations.

This allows optimization for:

- obstacle avoidance;
- joint-limit avoidance;
- energy reduction;
- manipulability;
- posture improvement.

A human arm is a good example.

We can keep the hand at nearly the same position while moving the elbow.

That is redundancy.

---

## 66–68 min — Singularities as a Mechanism Property

Even though we will study singularities in detail later, it is important to introduce the concept here.

A singular configuration is a posture where the mechanism loses one or more instantaneous motion capabilities.

For a robot,

$$
\dot{x}=J(q)\dot{q}
$$

where $J(q)$ is the Jacobian matrix.

A singularity occurs when the Jacobian loses rank.

For a square Jacobian, this is often identified by:

$$
\det J(q)=0
$$

At a singularity:

- certain Cartesian motions may become impossible;
- joint velocities may become very large;
- control may become difficult.

Singularities are therefore partly a consequence of the mechanism geometry.

Mechanism design directly influences where singularities occur.

---

## 68–69 min — Mechanism Selection for Applications

Let us consider a few application examples.

For high-speed electronics assembly, which mechanism is appropriate?

Often:

$$
\text{SCARA}
$$

For high-speed packaging?

Often:

$$
\text{Delta Robot}
$$

For automotive welding?

Often:

$$
\text{6-axis articulated robot}
$$

For large rectangular material handling?

Often:

$$
\text{Cartesian gantry robot}
$$

For flight simulation?

Often:

$$
\text{Stewart platform}
$$

So robot mechanism selection depends strongly on the task.

There is no universally best robot mechanism.

The correct design depends on:

- workspace;
- payload;
- speed;
- stiffness;
- orientation requirements;
- cost;
- environment.

---

## 69–70 min — Summary and Review Questions

Let us summarize today's lecture.

A robot mechanism is formed by:

$$
\boxed{
\text{Links}+\text{Joints}
}
$$

The joints define the robot's degrees of freedom.

The main joint types are:

$$
R=\text{revolute}
$$

and

$$
P=\text{prismatic}
$$

Robot mechanisms may be:

- serial;
- parallel;
- hybrid.

Serial robots provide large workspace and good dexterity.

Parallel robots provide high stiffness and high dynamic performance.

The major robot configurations include:

- Cartesian;
- cylindrical;
- spherical;
- SCARA;
- articulated;
- Delta;
- Stewart-platform mechanisms.

The mechanism determines:

$$
\boxed{
\text{Workspace}
+
\text{DOF}
+
\text{Stiffness}
+
\text{Payload}
+
\text{Speed}
+
\text{Singularity Structure}
}
$$

Please consider these questions before the next lecture:

1. What is the difference between a link and a joint?
2. What does degree of freedom mean?
3. Why does a free rigid body in 3D have six degrees of freedom?
4. What is the difference between an open-chain and a closed-chain mechanism?
5. Why are parallel robots generally stiffer than serial robots?
6. Why does a serial robot tend to accumulate positioning error?
7. What is the difference between reachable workspace and dexterous workspace?
8. What is kinematic redundancy?
9. Why can singularities be considered a mechanism-design issue?
10. Which robot mechanism would you select for welding, packaging, assembly, and heavy material handling, and why?

In the next section, **2-2. Construction Parts of Robot Mechanisms**, we will move from the overall mechanism concept to the physical components used to build a robot: links, joints, bearings, shafts, reducers, couplings, servo motors, brakes, encoders, end effectors, structural materials, and mechanical design requirements.

## Prompt:
9/26/2026, 2:10:25 AM

nx

## Response:
9/26/2026, 2:10:28 AM

# Section 2-2. Construction Parts of Robot Mechanisms

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous section, we discussed the overall structure of robot mechanisms.

We introduced:

- links;
- joints;
- degrees of freedom;
- serial mechanisms;
- parallel mechanisms;
- workspace;
- redundancy;
- singularities.

Today, we will go one level deeper.

Our topic is:

**The Construction Parts of Robot Mechanisms.**

In other words, we will examine the actual physical components from which a robot mechanism is built.

A real robot is not made only of abstract links and joints.

It requires:

- structural members;
- bearings;
- shafts;
- reducers;
- couplings;
- servo motors;
- brakes;
- encoders;
- cables;
- end effectors;
- protective covers;
- fastening elements.

So today we will move from the kinematic idea of a robot to its mechanical realization.

A useful summary is:

$$
\boxed{
\text{Robot Mechanism}
=
\text{Structure}
+
\text{Joints}
+
\text{Transmission}
+
\text{Actuator}
+
\text{Sensor}
+
\text{End Effector}
}
$$

By the end of the lecture, you should understand the major construction elements and their engineering roles.

---

## 5–12 min — Structural Links

Let us begin with robot links.

A link is usually modeled as a rigid body.

But in practice, a link has:

- mass;
- elasticity;
- inertia;
- manufacturing tolerances;
- thermal deformation.

The structure of a link strongly influences robot performance.

The main design objectives are:

- high stiffness;
- low mass;
- high strength;
- low inertia.

These objectives are sometimes conflicting.

If we make a link very thick, stiffness increases, but mass also increases.

If mass increases, actuator torque requirements also increase.

The basic relationship between torque and angular acceleration is:

$$
\tau = I\alpha
$$

where:

- $\tau$ is torque;
- $I$ is rotational inertia;
- $\alpha$ is angular acceleration.

So lower inertia allows faster acceleration.

This is why robot links are often designed as hollow structures rather than solid blocks.

Typical cross-sections include:

- box sections;
- ribbed castings;
- tubular sections;
- shell structures.

Common materials include:

- steel;
- aluminum alloys;
- cast iron;
- magnesium alloys;
- carbon-fiber composites.

Steel has high stiffness and strength, but relatively high density.

Aluminum reduces mass.

Composite materials can provide excellent stiffness-to-mass ratio, but may be more expensive.

---

## 12–18 min — Joint Construction

Now let us examine robot joints.

A joint must allow the desired motion while resisting undesired motion.

A typical revolute robot joint contains:

- shaft;
- bearings;
- reducer;
- motor;
- encoder;
- brake;
- housing.

For a prismatic joint, we may use:

- linear guide;
- ball screw;
- linear motor;
- rack-and-pinion mechanism.

The design of the joint is one of the most critical aspects of robot construction.

The joint must provide:

- low friction;
- high stiffness;
- small backlash;
- sufficient load capacity;
- accurate position measurement.

In robotics, even a small joint error can produce a large end-effector error.

For example, suppose a link length is $L$ and the joint angle error is $\Delta\theta$.

For small angles, the end displacement can be approximated as:

$$
\Delta x \approx L\Delta\theta
$$

If:

$$
L=1\text{ m}
$$

and

$$
\Delta\theta=0.001\text{ rad}
$$

then:

$$
\Delta x \approx 1\text{ mm}
$$

So precision in the joint is extremely important.

---

## 18–24 min — Bearings

Bearings support rotating or linear parts.

In robot joints, bearings must support combinations of:

- radial loads;
- axial loads;
- overturning moments.

Common bearing types include:

- deep groove ball bearings;
- angular-contact bearings;
- tapered roller bearings;
- crossed-roller bearings.

Crossed-roller bearings are especially common in robot joints.

Why?

Because they can support:

- radial load;
- axial load;
- moment load.

This makes them suitable for compact joint designs.

The bearing arrangement also influences joint stiffness.

A poorly supported shaft can deflect.

This deflection creates tool-position error.

So joint bearing design must consider not only strength, but also stiffness.

---

## 24–30 min — Shafts and Joint Output Members

A rotating joint usually includes a shaft or output flange.

The shaft transfers torque.

For a circular solid shaft under torque $T$, maximum shear stress is approximately:

$$
\tau_{\max}
=
\frac{16T}{\pi d^3}
$$

where $d$ is shaft diameter.

For a hollow shaft:

$$
\tau_{\max}
=
\frac{16TD_o}
{\pi(D_o^4-D_i^4)}
$$

Hollow shafts are very useful in robotics.

Why?

Because cables and hoses can pass through the center.

This improves cable management and reduces external interference.

A hollow joint may carry:

- motor cables;
- encoder cables;
- pneumatic hoses;
- communication lines.

Therefore, modern industrial robots often use hollow joint structures.

---

## 30–36 min — Servo Motors

Now let us discuss robot actuators.

The dominant actuator in modern industrial robots is the electric servo motor.

A servo motor is used because we need precise control of:

- position;
- velocity;
- torque.

Typical robot motors are:

- permanent-magnet synchronous motors;
- brushless AC servo motors;
- brushless DC motors.

The basic motor torque relation can be written as:

$$
\tau_m = K_t i
$$

where:

- $\tau_m$ is motor torque;
- $K_t$ is torque constant;
- $i$ is motor current.

Therefore, motor torque can be controlled by controlling current.

This is why current control is the innermost loop in many servo drives.

A robot motor must have:

- high torque-to-mass ratio;
- low rotor inertia;
- good thermal performance;
- accurate feedback.

The motor is often combined directly with a reducer in an integrated joint module.

---

## 36–42 min — Gear Reducers

Most robot joints use reduction gears.

Why?

Because servo motors generally rotate at relatively high speed but produce limited torque.

The reducer converts:

$$
\text{High Speed, Low Torque}
$$

into

$$
\text{Low Speed, High Torque}
$$

If the reduction ratio is $N$, then ideally:

$$
\omega_o=\frac{\omega_m}{N}
$$

and

$$
\tau_o=N\tau_m
$$

ignoring losses.

Common robot reducers include:

- harmonic drives;
- cycloidal reducers;
- planetary gear reducers.

Harmonic drives are compact and have very low backlash.

Cycloidal reducers have high torque capacity and good shock resistance.

Planetary reducers are robust and efficient.

The reducer strongly affects:

- backlash;
- torsional stiffness;
- positioning accuracy;
- efficiency;
- joint size.

---

## 42–47 min — Backlash and Compliance

Let us discuss two important transmission problems.

The first is backlash.

Backlash means there is a small motion reversal before torque is transmitted.

This creates positioning error.

The second is compliance.

A transmission is not perfectly rigid.

If torque is applied, the transmission twists.

We can model this as a torsional spring:

$$
\tau = k_t(\theta_m-\theta_l)
$$

where:

- $k_t$ is torsional stiffness;
- $\theta_m$ is motor-side angle;
- $\theta_l$ is load-side angle.

If stiffness is low, vibration can occur.

For high-performance robot control, joint flexibility may need to be modeled.

So the real robot joint is not always:

$$
\text{motor angle}=\text{link angle}
$$

Instead, there may be elastic deformation between them.

---

## 47–51 min — Couplings

A coupling connects two shafts.

It transfers torque and may accommodate small alignment errors.

Common coupling types include:

- rigid couplings;
- bellows couplings;
- beam couplings;
- Oldham couplings.

For precision robotics, we want:

- high torsional stiffness;
- low backlash;
- low inertia.

Flexible couplings are useful when small shaft misalignment exists.

But excessive flexibility can reduce servo performance.

So coupling selection is a compromise.

---

## 51–55 min — Brakes

Many robot joints include brakes.

Why are brakes necessary?

Consider a vertical robot axis.

If electrical power is lost, gravity may cause the arm to fall.

A normally closed brake can hold the joint.

In normal operation, the brake is released electrically.

During power loss, the brake engages automatically.

Brakes are particularly important on:

- shoulder joints;
- vertical prismatic axes;
- heavy-load axes.

The brake is not usually used for continuous dynamic control.

Its main functions are:

- holding;
- emergency stopping;
- preventing unwanted motion.

---

## 55–59 min — Encoders and Position Sensors

Now let us discuss joint position measurement.

A robot controller must know the joint angles.

Common sensors include:

- incremental encoders;
- absolute encoders;
- resolvers.

An incremental encoder measures relative motion.

After power-up, a reference procedure may be required.

An absolute encoder provides a unique position value.

This is very useful in industrial robots.

For a joint angle:

$$
q_i=\theta_i
$$

the encoder provides an estimate:

$$
\hat q_i
$$

The control system uses this feedback.

Position resolution is important.

If the encoder has $N$ counts per revolution, the basic angular resolution is:

$$
\Delta\theta = \frac{2\pi}{N}
$$

Higher resolution allows finer motion measurement.

---

## 59–62 min — Linear Motion Components

Prismatic joints require linear motion mechanisms.

Common solutions include:

- ball screws;
- rack and pinion;
- belt drive;
- linear motor.

A ball screw converts rotation into translation.

The linear displacement is related to screw rotation by:

$$
x=\frac{p}{2\pi}\theta
$$

where $p$ is screw lead.

Ball screws provide:

- high efficiency;
- good precision;
- high stiffness.

Linear guides are used to support the moving carriage.

Common guide systems include:

- ball-type linear guides;
- roller-type linear guides.

Roller guides usually offer higher stiffness and load capacity.

---

## 62–65 min — End Effectors

The end effector is the part that interacts directly with the task.

Examples include:

- mechanical gripper;
- vacuum gripper;
- magnetic gripper;
- welding gun;
- spray gun;
- screwdriver;
- cutting tool;
- force sensor;
- surgical instrument.

For a gripper, we must consider:

- gripping force;
- stroke;
- finger geometry;
- object shape;
- friction.

A simple frictional grasp condition is:

$$
F_g \mu \geq F_{\text{required}}
$$

where:

- $F_g$ is gripping normal force;
- $\mu$ is friction coefficient.

The end effector strongly influences robot usefulness.

A general-purpose robot becomes task-specific through its end effector.

---

## 65–67 min — Cable Routing and Dress Packs

Now let us consider something often ignored in theoretical robotics: cables and hoses.

A real robot needs:

- motor cables;
- encoder cables;
- communication cables;
- pneumatic lines;
- hydraulic lines;
- process cables.

If these are poorly routed, they can:

- interfere with motion;
- fatigue;
- break;
- limit workspace.

Therefore, robot design includes cable management.

Modern robots often use:

- hollow wrists;
- internal cable routing;
- flexible cable carriers;
- dress packs.

This is a practical but very important aspect of robot construction.

---

## 67–69 min — Structural Stiffness and Natural Frequency

Robot structures must be stiff enough to avoid excessive deflection and vibration.

For a simple beam, deflection is strongly related to:

$$
\delta \propto \frac{1}{EI}
$$

where:

- $E$ is Young's modulus;
- $I$ is second moment of area.

So increasing section inertia can greatly improve stiffness.

Robot links are therefore often shaped to maximize $I$ while minimizing mass.

Dynamic stiffness is also important.

A simplified natural frequency is:

$$
\omega_n=\sqrt{\frac{k}{m}}
$$

If stiffness $k$ increases, natural frequency increases.

If moving mass $m$ increases, natural frequency decreases.

For high-speed robots, we generally want natural frequencies well above dominant excitation frequencies.

---

## 69–70 min — Summary and Review Questions

Let us summarize.

A real robot mechanism is constructed from many physical components.

The major parts are:

- links;
- joints;
- bearings;
- shafts;
- motors;
- reducers;
- couplings;
- brakes;
- encoders;
- linear guides;
- end effectors;
- cables and hoses.

The most important design objectives include:

$$
\boxed{
\text{High Stiffness}
+
\text{Low Mass}
+
\text{Low Backlash}
+
\text{High Accuracy}
+
\text{High Reliability}
}
$$

Remember also the important trade-offs.

Reducing mass improves dynamic performance.

Increasing stiffness improves accuracy.

Increasing reduction ratio increases torque but may reduce speed.

Adding structural strength may increase inertia.

Robot mechanism design is therefore always an optimization problem.

Before the next lecture, consider these questions:

1. Why are hollow robot links often preferred to solid links?
2. Why are crossed-roller bearings suitable for robot joints?
3. Why are gear reducers commonly used with servo motors?
4. What is the difference between backlash and compliance?
5. Why are absolute encoders valuable in industrial robots?
6. What are the advantages of harmonic and cycloidal reducers?
7. Why are brakes necessary on vertical robot joints?
8. How does joint stiffness affect positioning accuracy?
9. Why is cable routing an important part of robot mechanical design?
10. What are the main design trade-offs between stiffness, mass, and speed?

In the next section, we begin **Chapter 3: Robot Kinematics and Dynamics**, starting with **3-1. Representation of Position and Attitude**.

## Prompt:
9/26/2026, 2:14:45 AM

ext

## Response:
9/26/2026, 2:14:45 AM

# Section 3-1. Representation of Position and Attitude

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

Today we begin Chapter 3:

**Robot Kinematics and Dynamics.**

This chapter is mathematically more important than the previous chapters because it gives us the language used to describe robot motion.

Before we can calculate where a robot arm moves, how fast it moves, or what torque is required, we must first answer a fundamental question:

**How do we describe position and orientation mathematically?**

For a point, position is relatively easy.

For a rigid body, however, position alone is not sufficient.

A rigid body also has an orientation.

For example, suppose the robot hand is located at the point

$$
(500,\ 200,\ 400)\text{ mm}
$$

That tells us where the hand is located.

But it does not tell us whether the gripper is pointing upward, downward, forward, or sideways.

Therefore, a robot end effector requires both:

$$
\boxed{
\text{Position}
+
\text{Orientation}
}
$$

Together these define the **pose**.

By the end of today's lecture, you should understand:

1. coordinate frames;
2. representation of position vectors;
3. orientation using rotation matrices;
4. properties of rotation matrices;
5. rotations about the $x$, $y$, and $z$ axes;
6. composition of rotations;
7. Euler angles;
8. roll-pitch-yaw angles;
9. axis-angle representation;
10. why different attitude representations are needed in robotics.

---

## 5–12 min — Coordinate Frames

Let us begin with coordinate systems.

In robotics, nearly every geometric quantity is described relative to a coordinate frame.

A Cartesian coordinate frame has three mutually perpendicular axes:

$$
x,\ y,\ z
$$

We usually denote a coordinate frame by:

$$
\{A\}
$$

or

$$
\{B\}
$$

For example:

- $\{0\}$: base frame;
- $\{1\}$: first-link frame;
- $\{2\}$: second-link frame;
- $\{E\}$: end-effector frame;
- $\{W\}$: world frame.

The frame itself has two important elements:

1. an origin;
2. an orientation.

Suppose we have a point $P$.

Its coordinates relative to frame $\{A\}$ can be written as:

$$
{}^{A}p=
\begin{bmatrix}
p_x\\
p_y\\
p_z
\end{bmatrix}
$$

The superscript $A$ tells us that the components are expressed in coordinate frame $\{A\}$.

This notation is important.

The physical point does not change when we change the coordinate frame.

Only its coordinate representation changes.

So we should distinguish:

$$
\boxed{
\text{Physical point}
\neq
\text{Coordinates of the point}
}
$$

This is a very important idea.

---

## 12–18 min — Position Vector

Now let us consider position in more detail.

Suppose the point $P$ is located at:

$$
x=3,\quad y=2,\quad z=5
$$

in frame $\{A\}$.

Then:

$$
{}^{A}p=
\begin{bmatrix}
3\\
2\\
5
\end{bmatrix}
$$

This vector points from the origin of frame $\{A\}$ to the point $P$.

If the unit vectors of frame $\{A\}$ are:

$$
\hat{x}_A,\quad
\hat{y}_A,\quad
\hat{z}_A
$$

then:

$$
p=
3\hat{x}_A+2\hat{y}_A+5\hat{z}_A
$$

The distance from the origin is:

$$
\|p\|
=
\sqrt{x^2+y^2+z^2}
$$

Therefore:

$$
\|p\|
=
\sqrt{3^2+2^2+5^2}
=
\sqrt{38}
$$

So position in Cartesian space is straightforward.

The challenge comes when we represent orientation.

---

## 18–25 min — Why Orientation Is More Difficult

Let us take a simple example.

Suppose I hold a pen in my hand.

The center of the pen can remain in exactly the same position while I rotate the pen.

The position is unchanged.

But the orientation changes.

A rigid body in three-dimensional space therefore has six independent pose variables:

$$
\boxed{
3\text{ position}
+
3\text{ orientation}
}
$$

We often write the position as:

$$
p=
\begin{bmatrix}
x\\
y\\
z
\end{bmatrix}
$$

and describe orientation separately.

There are several ways to describe orientation:

- rotation matrix;
- Euler angles;
- roll-pitch-yaw angles;
- axis-angle;
- quaternion.

Each has advantages and disadvantages.

Today, rotation matrices will be our main representation because they are fundamental to robot kinematics.

---

## 25–34 min — Rotation Matrix

Suppose we have two coordinate frames:

$$
\{A\}
$$

and

$$
\{B\}
$$

Frame $\{B\}$ is rotated relative to frame $\{A\}$.

The orientation of frame $B$ relative to frame $A$ can be represented by a $3\times3$ matrix:

$$
{}^{A}R_B
$$

This is called a **rotation matrix**.

It has the form:

$$
{}^{A}R_B=
\begin{bmatrix}
r_{11}&r_{12}&r_{13}\\
r_{21}&r_{22}&r_{23}\\
r_{31}&r_{32}&r_{33}
\end{bmatrix}
$$

Each column represents one axis of frame $B$, expressed in frame $A$.

So we can write:

$$
{}^{A}R_B
=
\begin{bmatrix}
{}^{A}\hat{x}_B &
{}^{A}\hat{y}_B &
{}^{A}\hat{z}_B
\end{bmatrix}
$$

This interpretation is very important.

The first column tells us:

**Where does the $x$-axis of frame $B$ point when described in frame $A$?**

The second column tells us where the $y$-axis points.

The third tells us where the $z$-axis points.

---

## 34–40 min — Properties of Rotation Matrices

A rotation matrix has special mathematical properties.

The columns are unit vectors.

Therefore:

$$
\|r_1\|=1,\quad
\|r_2\|=1,\quad
\|r_3\|=1
$$

They are mutually orthogonal:

$$
r_1^Tr_2=0
$$

and similarly for the other pairs.

Therefore:

$$
R^TR=I
$$

This means:

$$
R^{-1}=R^T
$$

This is extremely useful.

Instead of computing a general matrix inverse, we only need to transpose the matrix.

Also:

$$
\det(R)=+1
$$

So a valid rotation matrix belongs to the special orthogonal group:

$$
R\in SO(3)
$$

You do not need group theory today, but you should remember that $SO(3)$ means the set of all valid 3D rotation matrices.

---

## 40–45 min — Basic Rotation About the x-Axis

Now let us derive the elementary rotations.

A rotation by angle $\theta$ about the $x$-axis is:

$$
R_x(\theta)
=
\begin{bmatrix}
1&0&0\\
0&\cos\theta&-\sin\theta\\
0&\sin\theta&\cos\theta
\end{bmatrix}
$$

Notice that the $x$-component does not change.

Only the $y$ and $z$ components rotate.

At:

$$
\theta=90^\circ
$$

we have:

$$
\cos90^\circ=0
$$

and

$$
\sin90^\circ=1
$$

Therefore:

$$
R_x(90^\circ)
=
\begin{bmatrix}
1&0&0\\
0&0&-1\\
0&1&0
\end{bmatrix}
$$

The sign convention follows the right-hand rule.

If the thumb of your right hand points along the positive axis, your curled fingers indicate the positive rotation direction.

---

## 45–49 min — Basic Rotation About the y-Axis

For rotation by $\theta$ about the $y$-axis:

$$
R_y(\theta)
=
\begin{bmatrix}
\cos\theta&0&\sin\theta\\
0&1&0\\
-\sin\theta&0&\cos\theta
\end{bmatrix}
$$

Again, the coordinate along the axis of rotation remains unchanged.

For a $90^\circ$ rotation:

$$
R_y(90^\circ)
=
\begin{bmatrix}
0&0&1\\
0&1&0\\
-1&0&0
\end{bmatrix}
$$

---

## 49–53 min — Basic Rotation About the z-Axis

For rotation about the $z$-axis:

$$
R_z(\theta)
=
\begin{bmatrix}
\cos\theta&-\sin\theta&0\\
\sin\theta&\cos\theta&0\\
0&0&1
\end{bmatrix}
$$

This is essentially the familiar two-dimensional rotation matrix embedded in three dimensions.

For a point:

$$
p=
\begin{bmatrix}
x\\
y\\
z
\end{bmatrix}
$$

after rotation about $z$:

$$
p'=
R_z(\theta)p
$$

Therefore:

$$
x'=x\cos\theta-y\sin\theta
$$

$$
y'=x\sin\theta+y\cos\theta
$$

$$
z'=z
$$

This equation appears repeatedly in robotics.

---

## 53–58 min — Composition of Rotations

Now we come to a very important point.

Multiple rotations are combined by matrix multiplication.

Suppose we first rotate by $R_1$ and then by $R_2$.

The combined rotation is:

$$
R=R_2R_1
$$

Be careful with order.

Rotation matrices do not generally commute.

That means:

$$
R_1R_2
\neq
R_2R_1
$$

This is one of the main differences between three-dimensional rotation and simple scalar addition.

For example:

$$
R_x(90^\circ)R_z(90^\circ)
$$

is generally different from:

$$
R_z(90^\circ)R_x(90^\circ)
$$

This is important in robot orientation.

If students remember only one warning from today's lecture, remember this:

$$
\boxed{
\text{Rotation order matters.}
}
$$

---

## 58–62 min — Coordinate Transformation Using Rotation Matrices

Suppose vector $p$ is expressed in frame $B$, but we want its coordinates in frame $A$.

Then:

$$
{}^{A}p
=
{}^{A}R_B
{}^{B}p
$$

This equation is fundamental.

Let us examine the notation carefully.

$$
{}^{A}R_B
$$

converts a vector represented in frame $B$ into frame $A$.

Therefore:

$$
{}^{A}p
=
{}^{A}R_B
{}^{B}p
$$

Conversely:

$$
{}^{B}p
=
{}^{B}R_A
{}^{A}p
$$

Since:

$$
{}^{B}R_A
=
({}^{A}R_B)^T
$$

we obtain:

$$
{}^{B}p
=
({}^{A}R_B)^T
{}^{A}p
$$

This is one of the most commonly used coordinate conversion formulas in robotics.

---

## 62–65 min — Euler Angles

A rotation matrix uses nine numbers.

But orientation has only three degrees of freedom.

Therefore, we often describe orientation using three angles.

One classical method is **Euler angles**.

Euler-angle conventions vary.

For example, one common sequence is:

$$
R=
R_z(\phi)
R_y(\theta)
R_z(\psi)
$$

This is sometimes called a $Z-Y-Z$ Euler-angle representation.

The important idea is that three successive rotations define the final orientation.

However, you must always specify the sequence.

Simply saying:

$$
\phi,\theta,\psi
$$

is not enough.

We must know which axes are used and in what order.

---

## 65–67 min — Roll, Pitch, and Yaw

Another widely used orientation representation is:

- roll;
- pitch;
- yaw.

A common convention is:

$$
R=
R_z(\psi)
R_y(\theta)
R_x(\phi)
$$

where:

- $\phi$: roll;
- $\theta$: pitch;
- $\psi$: yaw.

You can think of an aircraft.

Roll is rotation around the longitudinal axis.

Pitch moves the nose up or down.

Yaw turns the aircraft left or right.

This representation is intuitive.

However, it has a problem.

At certain orientations, two rotational axes become aligned.

This is associated with **gimbal lock**.

So angle-based representations are compact and intuitive, but can have singularities.

---

## 67–68 min — Axis-Angle Representation

Another elegant representation uses:

- one rotation axis;
- one rotation angle.

Suppose the unit rotation axis is:

$$
k=
\begin{bmatrix}
k_x\\
k_y\\
k_z
\end{bmatrix}
$$

with:

$$
\|k\|=1
$$

and the body rotates by angle:

$$
\theta
$$

Then the orientation is completely determined by:

$$
(k,\theta)
$$

This is called the **axis-angle representation**.

A useful formula, called Rodrigues' rotation formula, is:

$$
R
=
I\cos\theta
+
(1-\cos\theta)kk^T
+
[k]_\times\sin\theta
$$

where:

$$
[k]_\times
=
\begin{bmatrix}
0&-k_z&k_y\\
k_z&0&-k_x\\
-k_y&k_x&0
\end{bmatrix}
$$

This representation becomes important later in advanced kinematics and orientation interpolation.

---

## 68–69 min — Comparing Orientation Representations

Let us compare the main representations.

### Rotation matrix

Advantages:

- no representation singularity;
- easy composition;
- easy coordinate transformation.

Disadvantages:

- nine numbers for only three degrees of freedom;
- must satisfy orthogonality constraints.

### Euler or roll-pitch-yaw angles

Advantages:

- only three numbers;
- intuitive.

Disadvantages:

- order dependent;
- can have singularities.

### Axis-angle

Advantages:

- physically intuitive;
- useful for interpolation.

Disadvantages:

- not always convenient for repeated composition.

A fourth representation, the quaternion, is often used in computer graphics, drones, and advanced robotics.

We will not develop it deeply today, but you should know that it avoids some of the problems of Euler angles and is computationally efficient.

---

## 69–70 min — Summary and Review Questions

Let us summarize today's lecture.

A robot pose consists of:

$$
\boxed{
\text{Position}
+
\text{Orientation}
}
$$

Position is represented by:

$$
p=
\begin{bmatrix}
x\\
y\\
z
\end{bmatrix}
$$

Orientation is commonly represented using a rotation matrix:

$$
R\in SO(3)
$$

A valid rotation matrix satisfies:

$$
R^TR=I
$$

$$
R^{-1}=R^T
$$

$$
\det R=1
$$

The elementary rotations are:

$$
R_x(\theta),\quad
R_y(\theta),\quad
R_z(\theta)
$$

Multiple rotations are combined by multiplication:

$$
R=R_1R_2
$$

but:

$$
R_1R_2\neq R_2R_1
$$

in general.

The coordinate transformation equation is:

$$
\boxed{
{}^{A}p
=
{}^{A}R_B
{}^{B}p
}
$$

Orientation may also be represented by:

- Euler angles;
- roll-pitch-yaw angles;
- axis-angle;
- quaternions.

Please review these questions:

1. What is the difference between a physical point and its coordinate representation?
2. Why does a rigid body require both position and orientation?
3. What do the columns of a rotation matrix represent?
4. Why is $R^{-1}=R^T$?
5. Why does rotation order matter?
6. What is the difference between Euler angles and roll-pitch-yaw angles?
7. What is gimbal lock?
8. What are the advantages of a rotation matrix?
9. What is axis-angle representation?
10. Why do we need several different orientation representations in robotics?

In the next section, **3-2. Homogeneous Transformation**, we will combine position and orientation into a single $4\times4$ matrix and develop the mathematical tool that forms the foundation of robot forward kinematics.

## Prompt:
9/26/2026, 2:19:07 AM

next question, in more detail.

## Response:
9/26/2026, 2:19:07 AM

# Section 3-2. Homogeneous Transformation

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous section, we learned how to represent **position** and **orientation**.

We represented position by a vector:

$$
p=
\begin{bmatrix}
x\\
y\\
z
\end{bmatrix}
$$

and orientation by a rotation matrix:

$$
R\in SO(3)
$$

Today, we will combine these two ideas into one mathematical object.

That object is called the **homogeneous transformation matrix**.

This matrix is one of the most important tools in robotics.

If you understand homogeneous transformations well, then forward kinematics, inverse kinematics, coordinate conversion, tool transformation, camera calibration, and robot programming become much easier.

The key idea is:

$$
\boxed{
\text{Pose}
=
\text{Position}
+
\text{Orientation}
}
$$

and homogeneous transformation combines both into:

$$
\boxed{
T=
\begin{bmatrix}
R&p\\
0&1
\end{bmatrix}
}
$$

Today, we will study this matrix in detail.

By the end of this lecture, you should be able to:

1. explain why homogeneous coordinates are introduced;
2. construct a homogeneous transformation matrix;
3. interpret every part of the matrix;
4. transform points between coordinate frames;
5. multiply transformations;
6. compute inverse transformations;
7. understand frame chaining;
8. distinguish rotation and translation order;
9. solve numerical examples;
10. understand why homogeneous transformations are fundamental to robot kinematics.

---

## 5–12 min — Why We Need Homogeneous Transformation

Let us begin with a problem.

Suppose frame $\{B\}$ is rotated relative to frame $\{A\}$.

For rotation only, we already know:

$$
{}^{A}p
=
{}^{A}R_B
{}^{B}p
$$

But now suppose frame $B$ is also translated.

Then rotation alone is not enough.

We must write:

$$
{}^{A}p
=
{}^{A}R_B
{}^{B}p
+
{}^{A}p_B
$$

where:

- ${}^{A}R_B$ is orientation of frame $B$ relative to frame $A$;
- ${}^{A}p_B$ is the position of the origin of frame $B$, expressed in frame $A$.

This equation contains both multiplication and addition.

That is inconvenient when we need to combine many transformations.

For example, a six-axis robot may require:

$$
{}^{0}T_1
{}^{1}T_2
{}^{2}T_3
{}^{3}T_4
{}^{4}T_5
{}^{5}T_6
$$

We want one matrix operation that handles both rotation and translation.

This is why homogeneous coordinates are introduced.

---

## 12–18 min — Homogeneous Coordinates

A three-dimensional point:

$$
p=
\begin{bmatrix}
x\\
y\\
z
\end{bmatrix}
$$

is rewritten in homogeneous form as:

$$
\tilde p=
\begin{bmatrix}
x\\
y\\
z\\
1
\end{bmatrix}
$$

We add one extra coordinate.

Why?

Because this allows translation to be represented by matrix multiplication.

A homogeneous transformation matrix is:

$$
T=
\begin{bmatrix}
R&p\\
0&1
\end{bmatrix}
$$

or explicitly:

$$
T=
\begin{bmatrix}
r_{11}&r_{12}&r_{13}&p_x\\
r_{21}&r_{22}&r_{23}&p_y\\
r_{31}&r_{32}&r_{33}&p_z\\
0&0&0&1
\end{bmatrix}
$$

Then:

$$
\tilde p_A
=
T
\tilde p_B
$$

contains both rotation and translation.

That is the main advantage.

---

## 18–24 min — Physical Meaning of the Matrix

Let us now interpret the matrix carefully.

We write:

$$
{}^{A}T_B
=
\begin{bmatrix}
{}^{A}R_B & {}^{A}p_B\\
0&1
\end{bmatrix}
$$

The upper-left $3\times3$ block is:

$$
{}^{A}R_B
$$

This describes the orientation of frame $B$ relative to frame $A$.

The upper-right $3\times1$ vector is:

$$
{}^{A}p_B
$$

This gives the position of the origin of frame $B$, expressed in frame $A$.

So the entire matrix answers two questions:

1. Where is frame $B$?
2. How is frame $B$ oriented?

This means:

$$
\boxed{
{}^{A}T_B
=
\text{Pose of frame }B\text{ expressed relative to frame }A
}
$$

This notation must be understood very clearly.

---

## 24–30 min — Transforming a Point

Suppose a point $P$ is expressed in frame $B$ as:

$$
{}^{B}p
=
\begin{bmatrix}
x_B\\
y_B\\
z_B
\end{bmatrix}
$$

The homogeneous coordinate is:

$$
{}^{B}\tilde p
=
\begin{bmatrix}
x_B\\
y_B\\
z_B\\
1
\end{bmatrix}
$$

Then:

$$
{}^{A}\tilde p
=
{}^{A}T_B
{}^{B}\tilde p
$$

Expanding:

$$
\begin{bmatrix}
{}^{A}p\\
1
\end{bmatrix}
=
\begin{bmatrix}
{}^{A}R_B & {}^{A}p_B\\
0&1
\end{bmatrix}
\begin{bmatrix}
{}^{B}p\\
1
\end{bmatrix}
$$

Therefore:

$$
{}^{A}p
=
{}^{A}R_B
{}^{B}p
+
{}^{A}p_B
$$

So the homogeneous matrix simply packages the familiar equation into one multiplication.

---

## 30–36 min — Pure Translation Matrix

Let us consider pure translation.

If there is no rotation:

$$
R=I
$$

Then:

$$
T_{\text{trans}}
=
\begin{bmatrix}
1&0&0&d_x\\
0&1&0&d_y\\
0&0&1&d_z\\
0&0&0&1
\end{bmatrix}
$$

For a point:

$$
\tilde p=
\begin{bmatrix}
x\\
y\\
z\\
1
\end{bmatrix}
$$

we get:

$$
T_{\text{trans}}\tilde p
=
\begin{bmatrix}
x+d_x\\
y+d_y\\
z+d_z\\
1
\end{bmatrix}
$$

So translation has now become a matrix operation.

This is exactly why homogeneous coordinates are useful.

---

## 36–41 min — Pure Rotation Matrix in Homogeneous Form

A pure rotation can also be embedded into a $4\times4$ matrix.

For rotation about the $z$-axis:

$$
T_z(\theta)
=
\begin{bmatrix}
\cos\theta&-\sin\theta&0&0\\
\sin\theta&\cos\theta&0&0\\
0&0&1&0\\
0&0&0&1
\end{bmatrix}
$$

Similarly:

$$
T_x(\theta)
=
\begin{bmatrix}
1&0&0&0\\
0&\cos\theta&-\sin\theta&0\\
0&\sin\theta&\cos\theta&0\\
0&0&0&1
\end{bmatrix}
$$

and

$$
T_y(\theta)
=
\begin{bmatrix}
\cos\theta&0&\sin\theta&0\\
0&1&0&0\\
-\sin\theta&0&\cos\theta&0\\
0&0&0&1
\end{bmatrix}
$$

This means all rigid-body motions can be handled in the same matrix framework.

---

## 41–47 min — Composition of Transformations

Now we arrive at the most important operation.

Suppose frame $B$ is defined relative to frame $A$, and frame $C$ is defined relative to frame $B$.

We know:

$$
{}^{A}T_B
$$

and:

$$
{}^{B}T_C
$$

Then the pose of $C$ relative to $A$ is:

$$
\boxed{
{}^{A}T_C
=
{}^{A}T_B
{}^{B}T_C
}
$$

This is called transformation chaining.

Notice how the middle frame cancels conceptually:

$$
A\rightarrow B\rightarrow C
$$

giving:

$$
A\rightarrow C
$$

This notation is very useful.

If we have a serial robot:

$$
{}^0T_1
{}^1T_2
{}^2T_3
\cdots
{}^{n-1}T_n
$$

then:

$$
\boxed{
{}^0T_n
=
{}^0T_1
{}^1T_2
{}^2T_3
\cdots
{}^{n-1}T_n
}
$$

This equation is the foundation of forward kinematics.

---

## 47–52 min — Matrix Multiplication Is Not Commutative

This point is extremely important.

In general:

$$
T_1T_2
\neq
T_2T_1
$$

Why?

Because the order of physical motions matters.

Consider:

1. rotate $90^\circ$;
2. then translate along the current $x$-axis.

This gives a different final position from:

1. translate along $x$;
2. then rotate.

So:

$$
\boxed{
\text{Transformation order matters}
}
$$

This is one of the most common sources of error in robot kinematics.

Whenever you multiply transformations, ask:

- Which frame is this motion defined in?
- What is the order?
- Is the transformation pre-multiplied or post-multiplied?

Do not simply multiply matrices mechanically.

Always interpret them physically.

---

## 52–57 min — Inverse Homogeneous Transformation

Suppose we know:

$$
{}^{A}T_B
$$

but want:

$$
{}^{B}T_A
$$

We need the inverse:

$$
{}^{B}T_A
=
({}^{A}T_B)^{-1}
$$

Let:

$$
{}^{A}T_B
=
\begin{bmatrix}
R&p\\
0&1
\end{bmatrix}
$$

Then:

$$
\boxed{
T^{-1}
=
\begin{bmatrix}
R^T&-R^Tp\\
0&1
\end{bmatrix}
}
$$

This is important enough to memorize.

Why?

Because:

$$
R^{-1}=R^T
$$

for rotation matrices.

The inverse translation is not simply:

$$
-p
$$

It is:

$$
-R^Tp
$$

because the translation must be expressed in the inverse frame.

This is a common student mistake.

---

## 57–62 min — Numerical Example

Let us work through a simple example.

Suppose frame $B$ is rotated $90^\circ$ around the $z$-axis relative to frame $A$.

The rotation matrix is:

$$
{}^{A}R_B
=
\begin{bmatrix}
0&-1&0\\
1&0&0\\
0&0&1
\end{bmatrix}
$$

Suppose the origin of frame $B$ is located at:

$$
{}^{A}p_B
=
\begin{bmatrix}
2\\
3\\
0
\end{bmatrix}
$$

Then:

$$
{}^{A}T_B
=
\begin{bmatrix}
0&-1&0&2\\
1&0&0&3\\
0&0&1&0\\
0&0&0&1
\end{bmatrix}
$$

Now suppose point $P$ has coordinates in frame $B$:

$$
{}^{B}p
=
\begin{bmatrix}
1\\
0\\
0
\end{bmatrix}
$$

In homogeneous form:

$$
{}^{B}\tilde p
=
\begin{bmatrix}
1\\
0\\
0\\
1
\end{bmatrix}
$$

Then:

$$
{}^{A}\tilde p
=
{}^{A}T_B
{}^{B}\tilde p
$$

Therefore:

$$
{}^{A}\tilde p
=
\begin{bmatrix}
2\\
4\\
0\\
1
\end{bmatrix}
$$

So:

$$
{}^{A}p
=
\begin{bmatrix}
2\\
4\\
0
\end{bmatrix}
$$

Let us interpret this physically.

The local $x_B$-axis points in the global $+y_A$ direction.

So moving one unit along $x_B$ adds one unit to global $y$.

The origin of frame $B$ was at $(2,3,0)$.

Therefore the point becomes:

$$
(2,4,0)
$$

The mathematics and geometry agree.

---

## 62–65 min — Frame Transformation vs Point Transformation

This distinction is important.

A homogeneous matrix may be used to represent:

- a coordinate frame;
- the pose of a rigid body;
- a coordinate transformation;
- a rigid displacement.

These are closely related ideas, but students should not confuse them.

When we write:

$$
{}^{A}T_B
$$

we usually mean the pose of frame $B$ relative to frame $A$.

When we write:

$$
{}^{A}\tilde p
=
{}^{A}T_B
{}^{B}\tilde p
$$

we are using the same matrix as a coordinate transformation.

So the same matrix has two interpretations:

$$
\boxed{
\text{Pose representation}
}
$$

and

$$
\boxed{
\text{Coordinate transformation operator}
}
$$

This dual interpretation is extremely useful.

---

## 65–67 min — Homogeneous Transformation and Robot Links

Now let us connect this directly to a robot.

Suppose a robot has three links.

We assign coordinate frames:

$$
\{0\},\{1\},\{2\},\{3\}
$$

Then we define:

$$
{}^0T_1
$$

$$
{}^1T_2
$$

$$
{}^2T_3
$$

The end-effector pose is:

$$
{}^0T_3
=
{}^0T_1
{}^1T_2
{}^2T_3
$$

Each matrix depends on joint variables.

For example, for a revolute joint:

$$
T_i=T_i(\theta_i)
$$

For a prismatic joint:

$$
T_i=T_i(d_i)
$$

Therefore:

$$
{}^0T_n
=
T(q_1,q_2,\ldots,q_n)
$$

This is exactly the forward kinematic mapping.

---

## 67–68 min — Tool Frames and Work Frames

Homogeneous transformations are also very important in industrial robot programming.

An industrial robot usually has several frames:

- base frame;
- world frame;
- joint frames;
- flange frame;
- tool frame;
- workpiece frame.

For example:

$$
{}^WT_E
$$

may describe the end-effector pose in the world frame.

A tool can be attached using:

$$
{}^ET_T
$$

Then the tool pose is:

$$
{}^WT_T
=
{}^WT_E
{}^ET_T
$$

Similarly, if a workpiece has frame $\{O\}$, a programmed point can be transformed through the frame chain.

This is why industrial robot programming relies heavily on homogeneous transformations.

---

## 68–69 min — Common Errors

Before finishing, let us discuss common mistakes.

### Mistake 1: confusing frame direction

$$
{}^AT_B
$$

is not the same as:

$$
{}^BT_A
$$

They are inverses.

### Mistake 2: reversing multiplication order

$$
T_1T_2
$$

is generally not equal to:

$$
T_2T_1
$$

### Mistake 3: treating inverse translation as only $-p$

The correct inverse is:

$$
-R^Tp
$$

### Mistake 4: forgetting which frame a vector is expressed in

Always use notation carefully.

### Mistake 5: mixing active and passive rotation interpretations

Be consistent about whether you are rotating a physical vector or changing coordinate representation.

---

## 69–70 min — Summary and Review Questions

Let us summarize the main ideas.

A homogeneous transformation combines rotation and translation:

$$
\boxed{
T=
\begin{bmatrix}
R&p\\
0&1
\end{bmatrix}
}
$$

It transforms homogeneous point coordinates using:

$$
\boxed{
{}^{A}\tilde p
=
{}^{A}T_B
{}^{B}\tilde p
}
$$

Transformation chaining is:

$$
\boxed{
{}^{A}T_C
=
{}^{A}T_B
{}^{B}T_C
}
$$

The inverse is:

$$
\boxed{
T^{-1}
=
\begin{bmatrix}
R^T&-R^Tp\\
0&1
\end{bmatrix}
}
$$

And for a serial robot:

$$
\boxed{
{}^0T_n
=
{}^0T_1
{}^1T_2
\cdots
{}^{n-1}T_n
}
$$

This last equation will become the foundation of the next section.

Please review these questions:

1. Why are homogeneous coordinates introduced?
2. What do the $R$ and $p$ blocks of a homogeneous matrix represent?
3. Why is the transformation matrix $4\times4$ rather than $3\times3$?
4. How do we transform a point from one coordinate frame to another?
5. Why does transformation order matter?
6. How do we chain multiple coordinate transformations?
7. How is the inverse homogeneous transformation derived?
8. Why is the inverse translation $-R^Tp$, rather than simply $-p$?
9. What is the difference between a frame pose and a coordinate transformation?
10. How are homogeneous transformations used in a serial robot?
11. How are tool and workpiece frames handled?
12. What mistakes commonly occur when multiplying transformations?

In the next section, **3-3. Robot Kinematics**, we will use homogeneous transformation matrices to derive the forward kinematics of robot manipulators, introduce systematic frame assignment, develop the Denavit-Hartenberg approach, and solve multi-link examples step by step.

## Prompt:
9/26/2026, 2:23:27 AM

next question, in more detail.

## Response:
9/26/2026, 2:23:28 AM

# Section 3-3. Robot Kinematics

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous section, we studied homogeneous transformations.

We learned how to represent the pose of one coordinate frame relative to another using

$$
{}^{A}T_B
=
\begin{bmatrix}
{}^{A}R_B & {}^{A}p_B\\
0&1
\end{bmatrix}
$$

Today, we will use that tool to answer one of the most fundamental questions in robotics:

**If I know all robot joint variables, where is the end effector?**

This is the problem of **forward kinematics**.

For a robot with joint vector

$$
q=
\begin{bmatrix}
q_1&q_2&\cdots&q_n
\end{bmatrix}^{T}
$$

the forward kinematics gives the end-effector pose

$$
x=f(q)
$$

or, more precisely,

$$
{}^{0}T_n=T(q_1,q_2,\ldots,q_n)
$$

This section is extremely important because nearly everything later depends on it:

- inverse kinematics;
- velocity kinematics;
- Jacobians;
- dynamics;
- trajectory planning;
- control.

By the end of today’s lecture, you should understand:

1. the definition of forward kinematics;
2. the relationship between joint space and task space;
3. frame assignment along a robot;
4. transformation chaining;
5. the Denavit-Hartenberg convention;
6. the four DH parameters;
7. how to construct a DH table;
8. how to derive forward kinematics from the DH table;
9. how to solve simple planar robots;
10. how to interpret the result physically.

---

## 5–10 min — What Is Robot Kinematics?

Kinematics studies motion without considering the forces that cause that motion.

So in kinematics, we ask:

- Where is the robot?
- How is it oriented?
- How do joint motions affect end-effector motion?

But we do not yet ask:

- What torque is required?
- What force is needed?
- What is the inertia?

Those questions belong to dynamics.

The central relationship in robot kinematics is

$$
\boxed{
x=f(q)
}
$$

where

- $q$ is the vector of joint variables;
- $x$ is the pose of the end effector.

For a serial robot, $q$ may be

$$
q=
\begin{bmatrix}
\theta_1&\theta_2&\cdots&\theta_n
\end{bmatrix}^{T}
$$

for revolute joints, or include $d_i$ for prismatic joints.

The output $x$ contains both position and orientation.

One way to represent $x$ is through a homogeneous transformation:

$$
{}^0T_n
$$

So forward kinematics is really the mapping

$$
\boxed{
q
\rightarrow
{}^0T_n
}
$$

---

## 10–15 min — Joint Space and Cartesian Space

Let us distinguish two important spaces.

### Joint space

Joint space uses the robot joint variables as coordinates.

For a 6-axis robot,

$$
q=
\begin{bmatrix}
q_1\\
q_2\\
q_3\\
q_4\\
q_5\\
q_6
\end{bmatrix}
$$

A point in joint space tells us the configuration of the robot.

### Cartesian or task space

Task space describes the end effector in physical space.

A common representation is

$$
x=
\begin{bmatrix}
p\\
\phi
\end{bmatrix}
$$

where

$$
p=
\begin{bmatrix}
x\\
y\\
z
\end{bmatrix}
$$

and $\phi$ represents orientation parameters.

So the robot kinematic problem is to convert between

$$
\boxed{
\text{Joint Space}
\leftrightarrow
\text{Task Space}
}
$$

Forward kinematics is:

$$
q\rightarrow x
$$

Inverse kinematics is:

$$
x\rightarrow q
$$

We study the first today and the second in the next section.

---

## 15–20 min — Serial Chain and Frame Assignment

Consider a serial robot with $n$ joints.

We assign one coordinate frame to each link:

$$
\{0\},\{1\},\{2\},\ldots,\{n\}
$$

Frame $\{0\}$ is usually attached to the base.

Frame $\{n\}$ is attached to the end effector.

Between every pair of neighboring frames, we define a transformation:

$$
{}^{i-1}T_i
$$

The complete forward kinematics is then

$$
\boxed{
{}^{0}T_n
=
{}^{0}T_1
{}^{1}T_2
\cdots
{}^{n-1}T_n
}
$$

This is just repeated use of the homogeneous transformation rule from the previous section.

The challenge is not the multiplication itself.

The real challenge is:

**How should we assign the frames systematically?**

That is why the Denavit-Hartenberg convention was developed.

---

## 20–27 min — Denavit-Hartenberg Convention

The Denavit-Hartenberg convention, usually called the **DH convention**, provides a systematic way to assign coordinate frames and describe the relative pose between neighboring links.

For each joint-link pair, we use four parameters:

$$
\boxed{
\theta_i,\ d_i,\ a_i,\ \alpha_i
}
$$

These are called the DH parameters.

Let us define them carefully.

### 1. Joint angle $\theta_i$

$\theta_i$ is the rotation about the $z_{i-1}$-axis.

For a revolute joint:

$$
\theta_i=\text{joint variable}
$$

For a prismatic joint, $\theta_i$ is constant.

### 2. Joint offset $d_i$

$d_i$ is the translation along the $z_{i-1}$-axis.

For a prismatic joint:

$$
d_i=\text{joint variable}
$$

For a revolute joint, $d_i$ is usually constant.

### 3. Link length $a_i$

$a_i$ is the distance between two consecutive joint axes, measured along the $x_i$-axis.

### 4. Link twist $\alpha_i$

$\alpha_i$ is the angle between two consecutive $z$-axes, measured about the $x_i$-axis.

These four quantities completely describe the rigid transformation between neighboring frames under the standard DH convention.

---

## 27–33 min — DH Transformation Matrix

The standard DH transformation from frame $i-1$ to frame $i$ can be written as the product

$$
{}^{i-1}T_i
=
R_z(\theta_i)
T_z(d_i)
T_x(a_i)
R_x(\alpha_i)
$$

This gives

$$
{}^{i-1}T_i
=
\begin{bmatrix}
c_{\theta_i}
&
-s_{\theta_i}c_{\alpha_i}
&
s_{\theta_i}s_{\alpha_i}
&
a_i c_{\theta_i}
\\
s_{\theta_i}
&
c_{\theta_i}c_{\alpha_i}
&
-c_{\theta_i}s_{\alpha_i}
&
a_i s_{\theta_i}
\\
0
&
s_{\alpha_i}
&
c_{\alpha_i}
&
d_i
\\
0&0&0&1
\end{bmatrix}
$$

where

$$
c_{\theta_i}=\cos\theta_i,\qquad
s_{\theta_i}=\sin\theta_i
$$

and similarly

$$
c_{\alpha_i}=\cos\alpha_i,\qquad
s_{\alpha_i}=\sin\alpha_i
$$

This is one of the most important matrices in introductory robotics.

You should understand where it comes from, not only memorize it.

---

## 33–38 min — Geometric Meaning of the DH Sequence

Let us interpret the DH sequence physically.

Starting from frame $i-1$:

1. rotate about $z_{i-1}$ by $\theta_i$;
2. translate along $z_{i-1}$ by $d_i$;
3. translate along the new $x_i$ direction by $a_i$;
4. rotate about $x_i$ by $\alpha_i$.

So:

$$
R_z(\theta_i)
\rightarrow
T_z(d_i)
\rightarrow
T_x(a_i)
\rightarrow
R_x(\alpha_i)
$$

The reason this works is that every neighboring pair of joint axes can be related using exactly these four geometric operations.

The DH convention therefore reduces a complicated three-dimensional link relationship to four scalar parameters.

---

## 38–45 min — Example 1: Two-Link Planar Robot

Let us now solve the simplest important example.

Consider a two-link planar robot with two revolute joints.

Link lengths are:

$$
L_1,\quad L_2
$$

Joint angles are:

$$
\theta_1,\quad \theta_2
$$

Because the motion is planar, all joint axes are parallel to the $z$-axis.

Therefore:

$$
\alpha_1=0,\qquad \alpha_2=0
$$

and we take:

$$
d_1=0,\qquad d_2=0
$$

The DH table is

| Joint $i$ | $\theta_i$ | $d_i$ | $a_i$ | $\alpha_i$ |
|---|---:|---:|---:|---:|
| 1 | $\theta_1$ | 0 | $L_1$ | 0 |
| 2 | $\theta_2$ | 0 | $L_2$ | 0 |

For joint 1:

$$
{}^0T_1
=
\begin{bmatrix}
c_1&-s_1&0&L_1c_1\\
s_1&c_1&0&L_1s_1\\
0&0&1&0\\
0&0&0&1
\end{bmatrix}
$$

For joint 2:

$$
{}^1T_2
=
\begin{bmatrix}
c_2&-s_2&0&L_2c_2\\
s_2&c_2&0&L_2s_2\\
0&0&1&0\\
0&0&0&1
\end{bmatrix}
$$

Then:

$$
{}^0T_2
=
{}^0T_1
{}^1T_2
$$

After multiplication:

$$
{}^0T_2
=
\begin{bmatrix}
c_{12}&-s_{12}&0&L_1c_1+L_2c_{12}\\
s_{12}&c_{12}&0&L_1s_1+L_2s_{12}\\
0&0&1&0\\
0&0&0&1
\end{bmatrix}
$$

where

$$
c_{12}=\cos(\theta_1+\theta_2)
$$

and

$$
s_{12}=\sin(\theta_1+\theta_2)
$$

Therefore, the end-effector position is

$$
\boxed{
x=L_1\cos\theta_1+L_2\cos(\theta_1+\theta_2)
}
$$

$$
\boxed{
y=L_1\sin\theta_1+L_2\sin(\theta_1+\theta_2)
}
$$

and the end-effector orientation is

$$
\boxed{
\phi=\theta_1+\theta_2
}
$$

This result is fundamental.

---

## 45–50 min — Physical Interpretation of the 2R Equations

Let us interpret the equations physically.

The first link contributes:

$$
\begin{bmatrix}
L_1\cos\theta_1\\
L_1\sin\theta_1
\end{bmatrix}
$$

The second link contributes:

$$
\begin{bmatrix}
L_2\cos(\theta_1+\theta_2)\\
L_2\sin(\theta_1+\theta_2)
\end{bmatrix}
$$

So the end-effector position is simply the vector sum of the two link vectors.

This is a good reminder:

The matrix method is systematic, but the geometry must still make physical sense.

If your final equation gives a position that contradicts the physical geometry, you probably made an error in frame assignment or matrix multiplication.

---

## 50–54 min — Numerical Example of 2R Forward Kinematics

Let us use numbers.

Suppose

$$
L_1=1\text{ m},\qquad
L_2=0.8\text{ m}
$$

and

$$
\theta_1=30^\circ,\qquad
\theta_2=45^\circ
$$

Then:

$$
\theta_1+\theta_2=75^\circ
$$

The $x$-coordinate is

$$
x
=
1\cos30^\circ
+
0.8\cos75^\circ
$$

Using

$$
\cos30^\circ\approx0.8660
$$

and

$$
\cos75^\circ\approx0.2588
$$

we obtain

$$
x
\approx
0.8660+0.2070
=
1.0730\text{ m}
$$

The $y$-coordinate is

$$
y
=
1\sin30^\circ
+
0.8\sin75^\circ
$$

Using

$$
\sin30^\circ=0.5
$$

and

$$
\sin75^\circ\approx0.9659
$$

we obtain

$$
y
\approx
0.5+0.7727
=
1.2727\text{ m}
$$

Therefore:

$$
\boxed{
p_E
\approx
\begin{bmatrix}
1.073\\
1.273
\end{bmatrix}
\text{ m}
}
$$

and the orientation is

$$
\phi=75^\circ
$$

This simple example shows how joint angles map into Cartesian pose.

---

## 54–58 min — Example 2: Revolute-Prismatic Robot

Now consider a simple two-joint robot with:

- joint 1 revolute;
- joint 2 prismatic.

Let

$$
q_1=\theta_1
$$

and

$$
q_2=d_2
$$

Suppose the prismatic joint extends along the direction established by joint 1.

Then the end-effector position can be written approximately as

$$
x=(L+d_2)\cos\theta_1
$$

$$
y=(L+d_2)\sin\theta_1
$$

This example is useful because it shows the difference between joint types.

For a revolute joint, the variable is angular:

$$
q_i=\theta_i
$$

For a prismatic joint, the variable is linear:

$$
q_i=d_i
$$

In the DH table, only one of the two corresponding parameters changes.

---

## 58–62 min — DH Frame Assignment Procedure

Students often struggle more with frame assignment than with the matrix itself.

A practical sequence is:

### Step 1

Identify every joint axis.

For the standard DH method, assign the $z_{i-1}$-axis along joint $i$'s axis.

### Step 2

Determine the common normal between consecutive $z$-axes.

Assign the $x_i$-axis along that common normal.

### Step 3

Place the origin where the common normal intersects the joint axis, when possible.

### Step 4

Determine the $y_i$-axis using the right-hand rule.

### Step 5

Read off the four DH parameters:

$$
\theta_i,\quad d_i,\quad a_i,\quad \alpha_i
$$

### Step 6

Build each matrix:

$$
{}^{i-1}T_i
$$

### Step 7

Multiply them in order:

$$
{}^0T_n
=
{}^0T_1
{}^1T_2
\cdots
{}^{n-1}T_n
$$

Do not skip the frame sketch.

A clear frame diagram prevents many errors.

---

## 62–65 min — Standard DH vs Modified DH

You may encounter two DH conventions in textbooks and software:

- standard DH;
- modified DH.

They use the same four geometric parameters, but the frame assignment and transformation order differ.

This means you should never mix formulas from the two conventions.

For standard DH:

$$
{}^{i-1}T_i
=
R_z(\theta_i)
T_z(d_i)
T_x(a_i)
R_x(\alpha_i)
$$

Modified DH uses a different sequence.

The important practical rule is:

$$
\boxed{
\text{Choose one convention and use it consistently.}
}
$$

For this course, unless otherwise stated, we will use the standard DH convention.

---

## 65–67 min — Forward Kinematics of a General n-Link Robot

Now let us generalize.

For a serial robot with $n$ joints:

$$
A_i(q_i)
=
{}^{i-1}T_i
$$

Then the total transformation is

$$
\boxed{
{}^0T_n(q)
=
A_1(q_1)
A_2(q_2)
\cdots
A_n(q_n)
}
$$

We can partition the result as

$$
{}^0T_n
=
\begin{bmatrix}
{}^0R_n & {}^0p_n\\
0&1
\end{bmatrix}
$$

The position is:

$$
{}^0p_n
=
\begin{bmatrix}
x\\
y\\
z
\end{bmatrix}
$$

and orientation is:

$$
{}^0R_n
$$

So forward kinematics gives everything needed to describe the end-effector pose.

---

## 67–68 min — Tool and Base Transformations

In a real industrial robot, the mathematical chain is often longer than the joint chain.

For example:

$$
{}^WT_T
=
{}^WT_B
{}^BT_1
{}^1T_2
\cdots
{}^{n-1}T_n
{}^nT_T
$$

where:

- $W$: world frame;
- $B$: robot base frame;
- $T$: tool frame.

The last transformation

$$
{}^nT_T
$$

describes the tool offset from the robot flange.

This is very practical.

If you change the tool, the robot kinematics of the arm itself does not change.

You only update the tool transformation.

---

## 68–69 min — Common Kinematics Errors

Let us discuss some common mistakes.

### Mistake 1: wrong joint axis

If the $z$-axis is assigned incorrectly, the entire DH model becomes wrong.

### Mistake 2: wrong sign for $\alpha_i$

The twist angle must follow the right-hand rule.

### Mistake 3: confusing $a_i$ and $d_i$

Remember:

- $d_i$ is along $z$;
- $a_i$ is along $x$.

### Mistake 4: multiplying matrices in the wrong order

The chain must follow the physical order of frames.

### Mistake 5: forgetting whether an angle is in degrees or radians

In software and calculus, radians are usually assumed.

### Mistake 6: accepting algebra without checking geometry

Always test simple configurations.

For example, set all joint angles to zero and ask:

**Does the robot appear where I expect?**

This is an excellent validation method.

---

## 69–70 min — Summary and Review Questions

Let us summarize today's lecture.

Forward kinematics maps joint variables to end-effector pose:

$$
\boxed{
q\rightarrow x
}
$$

or

$$
\boxed{
q\rightarrow {}^0T_n
}
$$

For a serial robot:

$$
\boxed{
{}^0T_n
=
{}^0T_1
{}^1T_2
\cdots
{}^{n-1}T_n
}
$$

The Denavit-Hartenberg method uses four parameters:

$$
\boxed{
\theta_i,\ d_i,\ a_i,\ \alpha_i
}
$$

The standard DH matrix is

$$
{}^{i-1}T_i
=
R_z(\theta_i)
T_z(d_i)
T_x(a_i)
R_x(\alpha_i)
$$

For the two-link planar robot:

$$
\boxed{
x=L_1\cos\theta_1+L_2\cos(\theta_1+\theta_2)
}
$$

$$
\boxed{
y=L_1\sin\theta_1+L_2\sin(\theta_1+\theta_2)
}
$$

and

$$
\boxed{
\phi=\theta_1+\theta_2
}
$$

Please review these questions:

1. What is forward kinematics?
2. What is the difference between joint space and task space?
3. Why do we assign coordinate frames to every robot link?
4. What are the four DH parameters?
5. Which DH parameter is variable for a revolute joint?
6. Which DH parameter is variable for a prismatic joint?
7. What is the standard DH transformation sequence?
8. Why is the order of matrix multiplication important?
9. How do we obtain the end-effector pose of an $n$-joint serial robot?
10. Why should forward-kinematics results be checked using simple physical configurations?
11. What is the difference between standard and modified DH conventions?
12. How are tool offsets included in the forward kinematic chain?

In the next section, **3-4. Robot Inverse Kinematics**, we will solve the opposite and generally more difficult problem:

$$
\boxed{
\text{Given the desired end-effector pose, determine the joint variables.}
}
$$

We will study geometric solutions, algebraic solutions, multiple configurations such as elbow-up and elbow-down, workspace limitations, unreachable targets, wrist decomposition, and numerical inverse kinematics.

## Prompt:
9/26/2026, 2:27:48 AM

next question, in more detail.

## Response:
9/26/2026, 2:27:48 AM

# Section 3-4. Robot Inverse Kinematics

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous section, we studied **forward kinematics**.

The forward kinematics problem asks:

> If the joint variables are known, where is the end effector?

Mathematically,

$$
\boxed{
x=f(q)
}
$$

or, using homogeneous transformations,

$$
\boxed{
{}^0T_n=T(q)
}
$$

Today, we study the opposite problem:

> If the desired end-effector pose is known, what joint variables are required?

This is the **inverse kinematics problem**.

Mathematically,

$$
\boxed{
q=f^{-1}(x)
}
$$

However, unlike forward kinematics, inverse kinematics is often much more difficult.

Why?

Because inverse kinematics may have:

- one solution;
- several solutions;
- infinitely many solutions;
- or no solution.

That makes this topic one of the most important and interesting areas of robot kinematics.

By the end of today's lecture, you should understand:

1. what inverse kinematics means;
2. why it is more difficult than forward kinematics;
3. geometric and algebraic solution methods;
4. multiple robot configurations;
5. reachability conditions;
6. elbow-up and elbow-down solutions;
7. wrist-position decomposition;
8. orientation decomposition;
9. numerical inverse kinematics;
10. the effect of singularities and joint limits.

---

# 5–10 min — Forward vs Inverse Kinematics

Let us compare the two problems.

For forward kinematics:

$$
q
\rightarrow
x
$$

we know the joint variables and calculate the end-effector pose.

For inverse kinematics:

$$
x_d
\rightarrow
q
$$

we know the desired pose and calculate the joint variables.

Forward kinematics is usually straightforward because we multiply transformation matrices:

$$
{}^0T_n
=
{}^0T_1
{}^1T_2
\cdots
{}^{n-1}T_n
$$

Inverse kinematics requires us to solve the nonlinear equations created by that product.

For a simple two-link planar robot:

$$
x
=
L_1\cos\theta_1
+
L_2\cos(\theta_1+\theta_2)
$$

$$
y
=
L_1\sin\theta_1
+
L_2\sin(\theta_1+\theta_2)
$$

In forward kinematics, $\theta_1$ and $\theta_2$ are known.

In inverse kinematics, $x$ and $y$ are known, and we must solve for

$$
\theta_1,\theta_2
$$

That is a nonlinear problem.

---

# 10–15 min — Why Inverse Kinematics Is Difficult

There are several reasons inverse kinematics is difficult.

First, the equations are nonlinear.

Second, trigonometric functions can produce multiple solutions.

Third, the desired pose may lie outside the robot workspace.

Fourth, even if a mathematical solution exists, it may violate joint limits.

Fifth, some configurations are singular.

Sixth, redundant robots may have infinitely many solutions.

So inverse kinematics is not merely an equation-solving exercise.

It is also a geometric and physical feasibility problem.

A good inverse kinematics algorithm must answer three questions:

$$
\boxed{
\text{Can the robot reach the pose?}
}
$$

$$
\boxed{
\text{How many solutions exist?}
}
$$

$$
\boxed{
\text{Which solution should we choose?}
}
$$

---

# 15–20 min — General Form of the Problem

Suppose the desired end-effector pose is

$$
{}^0T_d
=
\begin{bmatrix}
R_d&p_d\\
0&1
\end{bmatrix}
$$

We want to find

$$
q=
\begin{bmatrix}
q_1&q_2&\cdots&q_n
\end{bmatrix}^{T}
$$

such that

$$
\boxed{
T(q)={}^0T_d
}
$$

The matrix equation contains both position and orientation requirements.

So inverse kinematics can be divided into two parts:

$$
\boxed{
\text{Position IK}
}
$$

and

$$
\boxed{
\text{Orientation IK}
}
$$

For many industrial six-axis robots, this separation can be exploited because the last three wrist axes intersect approximately at one point.

This is called **kinematic decoupling**.

We will return to that shortly.

---

# 20–28 min — Geometric Inverse Kinematics of a 2R Planar Robot

Let us begin with the classic two-link planar robot.

We have link lengths

$$
L_1,\quad L_2
$$

and desired end-effector position

$$
(x,y)
$$

The forward kinematics is

$$
x
=
L_1\cos\theta_1
+
L_2\cos(\theta_1+\theta_2)
$$

$$
y
=
L_1\sin\theta_1
+
L_2\sin(\theta_1+\theta_2)
$$

We want to solve for

$$
\theta_1,\theta_2
$$

First compute the distance from the base to the target:

$$
r=\sqrt{x^2+y^2}
$$

Now imagine a triangle formed by:

- link 1;
- link 2;
- the line from the robot base to the target.

By the law of cosines:

$$
r^2
=
L_1^2+L_2^2+2L_1L_2\cos\theta_2
$$

Therefore:

$$
\cos\theta_2
=
\frac{x^2+y^2-L_1^2-L_2^2}{2L_1L_2}
$$

Let

$$
D=
\frac{x^2+y^2-L_1^2-L_2^2}{2L_1L_2}
$$

Then

$$
\cos\theta_2=D
$$

Therefore:

$$
\sin\theta_2
=
\pm\sqrt{1-D^2}
$$

and

$$
\boxed{
\theta_2
=
\operatorname{atan2}
\left(
\pm\sqrt{1-D^2},
D
\right)
}
$$

This is the first important inverse kinematics result.

Notice the plus-minus sign.

That means we usually obtain two solutions.

---

# 28–34 min — Elbow-Up and Elbow-Down Solutions

The two solutions correspond physically to two different robot postures.

They are commonly called:

- elbow-up;
- elbow-down.

For the same target point, the end effector may be reached with the elbow above or below the line connecting the base and the target.

This is a very important concept.

Inverse kinematics is not necessarily unique.

In fact, the same Cartesian pose may correspond to several joint configurations.

For the 2R robot:

$$
\sin\theta_2>0
$$

may correspond to one posture, while

$$
\sin\theta_2<0
$$

corresponds to the other.

The exact naming depends on the geometry and coordinate convention.

The important idea is:

$$
\boxed{
\text{One Cartesian pose can correspond to multiple joint configurations.}
}
$$

---

# 34–40 min — Solving for $\theta_1$

Once $\theta_2$ is known, we solve for $\theta_1$.

Define

$$
\phi=\operatorname{atan2}(y,x)
$$

This is the angle from the base $x$-axis to the line connecting the base to the target.

Now define

$$
\beta
=
\operatorname{atan2}
\left(
L_2\sin\theta_2,
L_1+L_2\cos\theta_2
\right)
$$

Then:

$$
\boxed{
\theta_1=\phi-\beta
}
$$

Therefore:

$$
\boxed{
\theta_1
=
\operatorname{atan2}(y,x)
-
\operatorname{atan2}
\left(
L_2\sin\theta_2,
L_1+L_2\cos\theta_2
\right)
}
$$

This equation gives the shoulder angle corresponding to each elbow solution.

Because $\theta_2$ has two possible values, $\theta_1$ also obtains two corresponding values.

---

# 40–45 min — Numerical Example

Let us solve a numerical example.

Suppose:

$$
L_1=1\text{ m}
$$

$$
L_2=0.8\text{ m}
$$

and the desired point is

$$
x=1.0\text{ m}
$$

$$
y=1.0\text{ m}
$$

First calculate:

$$
D=
\frac{x^2+y^2-L_1^2-L_2^2}
{2L_1L_2}
$$

Substituting:

$$
D=
\frac{1^2+1^2-1^2-0.8^2}
{2(1)(0.8)}
$$

$$
D=
\frac{2-1-0.64}{1.6}
$$

$$
D=
\frac{0.36}{1.6}
$$

$$
D=0.225
$$

Therefore:

$$
\cos\theta_2=0.225
$$

and

$$
\sin\theta_2
=
\pm\sqrt{1-0.225^2}
$$

approximately:

$$
\sin\theta_2
\approx
\pm0.9744
$$

So:

$$
\theta_2
=
\operatorname{atan2}(0.9744,0.225)
$$

or

$$
\theta_2
=
\operatorname{atan2}(-0.9744,0.225)
$$

These give approximately:

$$
\theta_2\approx77.0^\circ
$$

and

$$
\theta_2\approx-77.0^\circ
$$

Now compute:

$$
\phi=\operatorname{atan2}(1,1)=45^\circ
$$

For the first solution:

$$
\beta
=
\operatorname{atan2}
\left(
0.8\sin77^\circ,
1+0.8\cos77^\circ
\right)
$$

approximately:

$$
\beta\approx33.7^\circ
$$

Therefore:

$$
\theta_1
\approx
45^\circ-33.7^\circ
$$

$$
\boxed{
\theta_1\approx11.3^\circ
}
$$

So one solution is approximately:

$$
\boxed{
(\theta_1,\theta_2)
=
(11.3^\circ,77.0^\circ)
}
$$

The second solution produces a different shoulder angle and the negative elbow angle.

Both reach the same target position.

---

# 45–49 min — Reachability Condition

Before solving inverse kinematics, we should first ask whether the target is reachable.

For the two-link planar robot:

$$
r=\sqrt{x^2+y^2}
$$

The target must satisfy:

$$
\boxed{
|L_1-L_2|
\le r
\le
L_1+L_2
}
$$

If

$$
r>L_1+L_2
$$

the point lies beyond maximum reach.

If

$$
r<|L_1-L_2|
$$

the point lies inside the inner unreachable region.

The same condition appears in the cosine equation.

For a valid real solution:

$$
-1\le D\le1
$$

If:

$$
|D|>1
$$

then

$$
\sqrt{1-D^2}
$$

is not real.

This directly indicates that the target is unreachable.

So inverse kinematics naturally includes workspace checking.

---

# 49–53 min — Number of Inverse Kinematic Solutions

Let us think about the possible number of solutions.

A target may have:

### No solution

The pose is outside the workspace or incompatible with orientation constraints.

### One solution

This often occurs at workspace boundaries or special configurations.

### Several discrete solutions

This is common for industrial robots.

A six-axis robot may have several combinations such as:

- shoulder left or right;
- elbow up or down;
- wrist flip or non-flip.

### Infinitely many solutions

This occurs for redundant robots.

For example, a 7-DOF robot performing a 6-DOF task may have a continuous family of solutions.

Therefore:

$$
\boxed{
\text{Inverse kinematics is fundamentally a solution-selection problem.}
}
$$

---

# 53–58 min — Six-Axis Industrial Robot and Kinematic Decoupling

Now let us consider a typical six-axis articulated robot.

For many industrial manipulators, the last three wrist axes intersect approximately at one point.

We call that point the **wrist center**.

This geometric property allows us to separate the inverse kinematics into two problems.

First:

$$
\boxed{
\text{Find joints 1, 2, 3 from wrist-center position}
}
$$

Second:

$$
\boxed{
\text{Find joints 4, 5, 6 from wrist orientation}
}
$$

This is called **kinematic decoupling**.

Suppose the desired tool pose is

$$
{}^0T_6
=
\begin{bmatrix}
{}^0R_6&{}^0p_6\\
0&1
\end{bmatrix}
$$

Let the tool's final-axis offset be $d_6$.

If

$$
a
=
{}^0R_6
\begin{bmatrix}
0\\
0\\
1
\end{bmatrix}
$$

is the end-effector $z$-axis direction, then the wrist center can often be found from

$$
\boxed{
p_W=p_6-d_6a
}
$$

Then joints 1–3 can be solved geometrically from $p_W$.

This is one of the most powerful tricks in classical robot inverse kinematics.

---

# 58–62 min — Orientation Inverse Kinematics

Once joints 1, 2, and 3 are known, we know the orientation of frame 3:

$$
{}^0R_3
$$

We also know the desired final orientation:

$$
{}^0R_6
$$

Therefore, the wrist orientation must satisfy

$$
{}^0R_6
=
{}^0R_3
{}^3R_6
$$

Multiply from the left by

$$
({}^0R_3)^T
$$

to obtain:

$$
\boxed{
{}^3R_6
=
({}^0R_3)^T
{}^0R_6
}
$$

Now

$$
{}^3R_6
$$

depends only on joints 4, 5, and 6.

If we know the wrist rotation sequence, we can compare matrix elements and solve for:

$$
\theta_4,\theta_5,\theta_6
$$

This is similar to extracting Euler angles from a rotation matrix.

---

# 62–65 min — Wrist Flip Solutions

The wrist orientation itself may have multiple solutions.

For example, suppose the wrist uses a rotation sequence similar to:

$$
R_z(\theta_4)
R_y(\theta_5)
R_z(\theta_6)
$$

Then one orientation may be produced by more than one set of wrist angles.

A common pair is called:

- wrist non-flip;
- wrist flip.

So the total number of solutions can grow quickly.

For example:

- 2 shoulder solutions;
- 2 elbow solutions;
- 2 wrist solutions.

This can produce up to:

$$
2\times2\times2=8
$$

kinematic branches for some six-axis robots.

Not every robot has exactly eight, but this gives a useful conceptual picture.

---

# 65–68 min — Joint Limits and Practical Feasibility

A mathematical solution is not automatically a usable solution.

Suppose inverse kinematics gives:

$$
\theta_2=210^\circ
$$

but the joint limit is:

$$
-120^\circ\le\theta_2\le120^\circ
$$

Then the solution is physically invalid.

Therefore, every inverse kinematic solution must be checked against:

$$
q_{i,\min}
\le
q_i
\le
q_{i,\max}
$$

We may also need to check:

- self-collision;
- collision with environment;
- cable limits;
- singularities;
- motor torque limits.

So practical inverse kinematics is not only:

$$
T_d\rightarrow q
$$

It is more correctly:

$$
\boxed{
T_d
\rightarrow
\{\text{candidate }q\}
\rightarrow
\text{constraints}
\rightarrow
\text{selected }q
}
$$

---

# 68–72 min — How Do We Choose Among Multiple Solutions?

Suppose four valid inverse kinematic solutions remain.

Which one should we use?

A common strategy is to choose the solution closest to the current robot configuration.

If the current configuration is

$$
q_c
$$

and a candidate solution is

$$
q^{(k)}
$$

we may minimize:

$$
\boxed{
J_k
=
\|q^{(k)}-q_c\|_W^2
}
$$

where $W$ is a weighting matrix.

This reduces unnecessary joint motion.

Other selection criteria may include:

- maximum distance from joint limits;
- maximum manipulability;
- minimum energy;
- minimum motion time;
- collision avoidance;
- preferred elbow posture.

This becomes very important in industrial robot trajectory planning.

---

# 72–77 min — Algebraic Inverse Kinematics

So far, we have used geometry.

Another approach is algebraic.

We start from

$$
T(q)=T_d
$$

and equate corresponding matrix elements.

For example:

$$
r_{11}(q)=r_{11,d}
$$

$$
r_{12}(q)=r_{12,d}
$$

and so on.

This produces nonlinear trigonometric equations.

We then simplify them using identities such as:

$$
\sin^2\theta+\cos^2\theta=1
$$

and

$$
\cos(a+b)
=
\cos a\cos b-\sin a\sin b
$$

Algebraic methods are systematic but can become very complicated for robots with many joints.

Geometric methods are often more intuitive when the mechanism has a convenient structure.

In practice, many analytic inverse kinematic derivations use both geometry and algebra.

---

# 77–83 min — Numerical Inverse Kinematics

Not every robot has a convenient closed-form inverse kinematic solution.

For complex robots, we often use numerical methods.

Suppose the current estimate is:

$$
q_k
$$

and the desired pose error is:

$$
e_k
$$

We can update the joints approximately using the Jacobian:

$$
\boxed{
\Delta q
=
J^\dagger e
}
$$

where:

$$
J^\dagger
$$

is the pseudoinverse of the Jacobian.

Then:

$$
q_{k+1}
=
q_k+\Delta q
$$

This process is repeated until the pose error becomes sufficiently small.

This is an iterative inverse kinematics method.

The general idea is:

$$
\boxed{
\text{Guess}
\rightarrow
\text{Compute Error}
\rightarrow
\text{Correct}
\rightarrow
\text{Repeat}
}
$$

Advantages:

- works for many robot structures;
- handles redundant systems;
- can include optimization.

Disadvantages:

- requires initial guess;
- may converge slowly;
- may fail near singularities;
- may converge to an undesired solution.

---

# 83–88 min — Jacobian Pseudoinverse and Redundancy

For a redundant robot, suppose:

$$
n>m
$$

where $n$ is the number of joints and $m$ is task dimension.

Then infinitely many joint velocities may produce the same task velocity.

A common pseudoinverse solution is:

$$
\boxed{
\dot q=J^\dagger \dot x
}
$$

More generally:

$$
\boxed{
\dot q
=
J^\dagger \dot x
+
(I-J^\dagger J)z
}
$$

The first term accomplishes the task.

The second term lies in the Jacobian null space and can be used for a secondary objective.

For example:

- avoid joint limits;
- avoid obstacles;
- improve manipulability.

We will study the Jacobian more formally in Section 3-5.

For today, just remember that numerical inverse kinematics and redundancy are closely connected to velocity kinematics.

---

# 88–92 min — Singularity Problems in Inverse Kinematics

Singularities create important difficulties.

At a singular configuration:

$$
\operatorname{rank}(J)
$$

decreases.

This means the robot loses instantaneous motion capability in one or more Cartesian directions.

Near a singularity, numerical inverse kinematics may produce very large joint corrections.

For example:

$$
\Delta q
=
J^{-1}e
$$

can become very large when $J$ is nearly singular.

In practice, a common solution is the damped least-squares inverse:

$$
\boxed{
J^\#=
J^T(JJ^T+\lambda^2I)^{-1}
}
$$

where:

$$
\lambda>0
$$

is a damping factor.

This sacrifices some exactness but improves numerical stability.

---

# 92–96 min — Orientation Error in Numerical IK

Position error is easy to understand:

$$
e_p=p_d-p
$$

Orientation error is more subtle.

One possible approach is to use a rotation error matrix:

$$
R_e=R_dR^T
$$

This matrix represents the rotation required to move from the current orientation to the desired orientation.

From $R_e$, we can derive an axis-angle error vector.

Then a complete task-space error may be written as:

$$
e=
\begin{bmatrix}
e_p\\
e_o
\end{bmatrix}
$$

where:

- $e_p$: position error;
- $e_o$: orientation error.

The iterative solver then tries to drive both toward zero.

This is a practical issue that becomes important in real robot software.

---

# 96–100 min — Common Student Mistakes

Let us discuss common inverse kinematics mistakes.

### Mistake 1: using only $\arccos$

If you compute

$$
\theta=\cos^{-1}(D)
$$

you may lose the second solution.

Using

$$
\operatorname{atan2}(\pm\sqrt{1-D^2},D)
$$

preserves both branches.

### Mistake 2: forgetting reachability

Always verify:

$$
|D|\le1
$$

for the 2R case.

### Mistake 3: ignoring joint limits

A mathematical solution may be physically unusable.

### Mistake 4: confusing angle branches

Angles differing by:

$$
2\pi
$$

represent the same orientation but may violate joint ranges differently.

### Mistake 5: choosing a solution without considering the current posture

A sudden branch change may cause large, unnecessary robot motion.

### Mistake 6: ignoring singularities

A pose may be reachable but difficult to pass through smoothly.

---

# 100–104 min — Engineering Example: Pick-and-Place

Suppose a six-axis robot is performing pick-and-place.

The vision system gives the target object pose:

$$
{}^WT_O
$$

The desired gripper pose relative to the object is:

$$
{}^OT_G
$$

Therefore, the desired gripper pose in world coordinates is:

$$
{}^WT_G
=
{}^WT_O
{}^OT_G
$$

Now inverse kinematics gives candidate robot configurations:

$$
q^{(1)},q^{(2)},\ldots,q^{(m)}
$$

The robot controller then filters those candidates according to:

- joint limits;
- collision;
- singularities;
- current configuration.

Finally, one configuration is selected.

So inverse kinematics sits between perception and motion generation:

$$
\boxed{
\text{Perception}
\rightarrow
\text{Desired Pose}
\rightarrow
\text{Inverse Kinematics}
\rightarrow
\text{Joint Command}
}
$$

---

# 104–108 min — Analytical vs Numerical IK

Let us compare the two main approaches.

### Analytical inverse kinematics

Advantages:

- very fast;
- exact branches can be found;
- useful for real-time industrial robots.

Disadvantages:

- difficult to derive;
- robot-specific;
- may not exist in simple closed form.

### Numerical inverse kinematics

Advantages:

- general;
- easy to adapt;
- works for redundant robots;
- can incorporate optimization.

Disadvantages:

- iterative;
- initial-guess dependent;
- singularity-sensitive;
- may converge to unwanted branches.

For many classical six-axis industrial robots, analytical IK is preferred.

For research robots, redundant manipulators, humanoids, and complex systems, numerical IK is very common.

---

# 108–112 min — A Useful Conceptual Summary

Inverse kinematics can be viewed as four successive questions.

### Question 1

Is the target geometrically reachable?

### Question 2

What mathematical solutions exist?

### Question 3

Which solutions satisfy physical constraints?

### Question 4

Which valid solution is best for the current task?

So we can write:

$$
\boxed{
\text{Desired Pose}
\rightarrow
\text{Reachability}
\rightarrow
\text{IK Solutions}
\rightarrow
\text{Constraint Filtering}
\rightarrow
\text{Solution Selection}
}
$$

This is a much more realistic picture than simply writing:

$$
q=f^{-1}(x)
$$

---

# 112–115 min — Summary and Review Questions

Let us summarize the main points.

Inverse kinematics determines joint variables from a desired end-effector pose:

$$
\boxed{
x_d\rightarrow q
}
$$

For a 2R planar robot:

$$
D=
\frac{x^2+y^2-L_1^2-L_2^2}
{2L_1L_2}
$$

and:

$$
\boxed{
\theta_2
=
\operatorname{atan2}
\left(
\pm\sqrt{1-D^2},
D
\right)
}
$$

Then:

$$
\boxed{
\theta_1
=
\operatorname{atan2}(y,x)
-
\operatorname{atan2}
\left(
L_2\sin\theta_2,
L_1+L_2\cos\theta_2
\right)
}
$$

The reachability condition is:

$$
\boxed{
|L_1-L_2|
\le
\sqrt{x^2+y^2}
\le
L_1+L_2
}
$$

For many six-axis industrial robots, we can separate:

$$
\boxed{
\text{Position IK}
+
\text{Orientation IK}
}
$$

using the wrist center.

Numerical inverse kinematics often uses:

$$
\boxed{
\Delta q=J^\dagger e
}
$$

and redundancy can be exploited through null-space motion.

The most important conceptual point is:

$$
\boxed{
\text{Inverse kinematics does not usually mean finding one answer. It means finding and selecting among feasible solutions.}
}
$$

For review, consider:

1. Why is inverse kinematics more difficult than forward kinematics?
2. Why can one end-effector pose correspond to several joint configurations?
3. What do elbow-up and elbow-down mean?
4. How do we test whether a 2R target is reachable?
5. Why is $\operatorname{atan2}$ preferable to using only $\arccos$?
6. What is kinematic decoupling?
7. What is the wrist center?
8. Why can a six-axis robot have several discrete inverse kinematic branches?
9. Why must joint limits be checked after solving the equations?
10. What is the difference between analytical and numerical inverse kinematics?
11. Why does numerical IK depend on the initial guess?
12. How do singularities affect inverse kinematics?
13. Why are redundant robots capable of infinitely many IK solutions?
14. How can multiple solutions be ranked for practical use?

The next section is **3-5. Robot Velocity Kinematics**, where we move from position relationships to differential motion and derive the Jacobian:

$$
\boxed{
\dot{x}=J(q)\dot q
}
$$

This equation will connect joint velocities, end-effector velocities, singularities, manipulability, and later robot dynamics and control.

## Prompt:
9/26/2026, 2:32:10 AM

next question, in more detail.

## Response:
9/26/2026, 2:32:15 AM

# Section 3-5. Robot Velocity Kinematics

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous sections, we studied position and orientation, homogeneous transformations, forward kinematics, and inverse kinematics.

Until now, we mainly asked questions such as:

**Where is the robot?**

and:

**What joint variables are required to reach a desired pose?**

Today, we move to the next level.

We ask:

**How fast is the robot moving?**

More specifically:

- How are joint velocities related to end-effector linear velocity?
- How are joint velocities related to end-effector angular velocity?
- How can we determine required joint speeds from desired Cartesian velocity?
- What happens near singular configurations?
- How do we use the Jacobian matrix?

The central equation of today's lecture is:

$$
\boxed{
\dot{x}=J(q)\dot{q}
}
$$

This equation is one of the most important equations in robotics.

Here:

- $\dot q$ is the vector of joint velocities;
- $\dot x$ is the end-effector velocity;
- $J(q)$ is the robot Jacobian.

By the end of the lecture, you should understand:

1. the meaning of velocity kinematics;
2. linear and angular velocity;
3. differential motion;
4. derivation of the Jacobian;
5. geometric and analytical Jacobians;
6. Jacobian of revolute and prismatic joints;
7. inverse velocity kinematics;
8. redundant robots;
9. singularities;
10. manipulability and velocity amplification.

---

## 5–10 min — From Position Kinematics to Velocity Kinematics

Let us begin with forward kinematics.

We already know:

$$
x=f(q)
$$

where $q$ is the joint vector.

If the joints change with time, then:

$$
q=q(t)
$$

and consequently:

$$
x=x(t)
$$

Differentiate the forward kinematic relationship with respect to time:

$$
\dot{x}
=
\frac{\partial f(q)}{\partial q}\dot{q}
$$

We define:

$$
\boxed{
J(q)=\frac{\partial f(q)}{\partial q}
}
$$

Therefore:

$$
\boxed{
\dot{x}=J(q)\dot{q}
}
$$

This is the basic differential kinematic relationship.

So the Jacobian is a matrix that transforms joint velocities into Cartesian velocities.

In other words:

$$
\boxed{
\text{Joint Velocity}
\rightarrow
\text{Jacobian}
\rightarrow
\text{End-Effector Velocity}
}
$$

---

## 10–16 min — What Is End-Effector Velocity?

For a point moving in 3D space, linear velocity is:

$$
v=
\begin{bmatrix}
v_x\\
v_y\\
v_z
\end{bmatrix}
$$

But a rigid body can also rotate.

Therefore, a general end-effector velocity contains:

- linear velocity;
- angular velocity.

We often write:

$$
\boxed{
V=
\begin{bmatrix}
v\\
\omega
\end{bmatrix}
}
$$

where:

$$
v=
\begin{bmatrix}
v_x\\
v_y\\
v_z
\end{bmatrix}
$$

and:

$$
\omega=
\begin{bmatrix}
\omega_x\\
\omega_y\\
\omega_z
\end{bmatrix}
$$

So the complete spatial velocity is a $6\times1$ vector:

$$
V=
\begin{bmatrix}
v_x\\
v_y\\
v_z\\
\omega_x\\
\omega_y\\
\omega_z
\end{bmatrix}
$$

For an $n$-joint robot, the Jacobian is generally:

$$
\boxed{
J\in\mathbb{R}^{6\times n}
}
$$

Thus:

$$
\boxed{
V=J(q)\dot q
}
$$

---

## 16–22 min — Physical Meaning of the Jacobian

Let us understand the Jacobian physically.

Suppose we have a 2-joint robot:

$$
q=
\begin{bmatrix}
q_1\\
q_2
\end{bmatrix}
$$

Then:

$$
\dot q=
\begin{bmatrix}
\dot q_1\\
\dot q_2
\end{bmatrix}
$$

The Jacobian may be written as:

$$
J=
\begin{bmatrix}
J_1&J_2
\end{bmatrix}
$$

where $J_1$ is the end-effector velocity produced by unit velocity at joint 1, and $J_2$ is the velocity produced by unit velocity at joint 2.

Therefore:

$$
V
=
J_1\dot q_1
+
J_2\dot q_2
$$

This is a very useful interpretation.

Each column of the Jacobian tells us:

> What end-effector velocity is produced if only that joint moves with unit speed?

This interpretation will help us derive the geometric Jacobian.

---

## 22–30 min — Example: 2R Planar Robot

Let us derive the Jacobian for a two-link planar robot.

From forward kinematics:

$$
x
=
L_1\cos\theta_1
+
L_2\cos(\theta_1+\theta_2)
$$

$$
y
=
L_1\sin\theta_1
+
L_2\sin(\theta_1+\theta_2)
$$

Differentiate $x$:

$$
\dot x
=
-L_1\sin\theta_1\dot\theta_1
-
L_2\sin(\theta_1+\theta_2)
(\dot\theta_1+\dot\theta_2)
$$

Collect terms:

$$
\dot x
=
\left[
-L_1\sin\theta_1
-
L_2\sin(\theta_1+\theta_2)
\right]\dot\theta_1
-
L_2\sin(\theta_1+\theta_2)\dot\theta_2
$$

Similarly:

$$
\dot y
=
L_1\cos\theta_1\dot\theta_1
+
L_2\cos(\theta_1+\theta_2)
(\dot\theta_1+\dot\theta_2)
$$

Therefore:

$$
\dot y
=
\left[
L_1\cos\theta_1
+
L_2\cos(\theta_1+\theta_2)
\right]\dot\theta_1
+
L_2\cos(\theta_1+\theta_2)\dot\theta_2
$$

So:

$$
\begin{bmatrix}
\dot x\\
\dot y
\end{bmatrix}
=
\begin{bmatrix}
-L_1s_1-L_2s_{12}
&
-L_2s_{12}
\\
L_1c_1+L_2c_{12}
&
L_2c_{12}
\end{bmatrix}
\begin{bmatrix}
\dot\theta_1\\
\dot\theta_2
\end{bmatrix}
$$

Therefore:

$$
\boxed{
J(\theta)
=
\begin{bmatrix}
-L_1s_1-L_2s_{12}
&
-L_2s_{12}
\\
L_1c_1+L_2c_{12}
&
L_2c_{12}
\end{bmatrix}
}
$$

This is the planar position Jacobian.

---

## 30–35 min — Interpretation of the 2R Jacobian

Look at the first column:

$$
\begin{bmatrix}
-L_1s_1-L_2s_{12}\\
L_1c_1+L_2c_{12}
\end{bmatrix}
$$

This tells us how the end effector moves if only joint 1 rotates.

The second column:

$$
\begin{bmatrix}
-L_2s_{12}\\
L_2c_{12}
\end{bmatrix}
$$

tells us how the end effector moves if only joint 2 rotates.

The Jacobian therefore captures the local motion geometry of the robot.

It changes with configuration.

So:

$$
\boxed{
J=J(q)
}
$$

The robot can have a very different velocity behavior at different postures.

---

## 35–41 min — Angular Velocity

Now let us discuss angular velocity.

For revolute joints, angular velocity contributions add along joint axes.

Suppose joint $i$ rotates with speed:

$$
\dot q_i
$$

and its axis, expressed in the base frame, is:

$$
z_{i-1}
$$

Then its contribution to end-effector angular velocity is:

$$
\omega_i=z_{i-1}\dot q_i
$$

Therefore, for several revolute joints:

$$
\omega
=
\sum_i z_{i-1}\dot q_i
$$

For a prismatic joint, there is no direct angular velocity contribution.

So for a prismatic joint:

$$
\omega_i=0
$$

This gives the rotational part of the geometric Jacobian.

---

## 41–48 min — Geometric Jacobian for a Revolute Joint

Now we derive the most important general formula.

Suppose joint $i$ is revolute.

Let:

- $z_{i-1}$ be its axis;
- $o_{i-1}$ be a point on the joint axis;
- $o_n$ be the end-effector position.

Then the linear velocity contribution is:

$$
\boxed{
J_{v_i}
=
z_{i-1}
\times
(o_n-o_{i-1})
}
$$

The angular velocity contribution is:

$$
\boxed{
J_{\omega_i}
=
z_{i-1}
}
$$

Therefore, the complete Jacobian column is:

$$
\boxed{
J_i
=
\begin{bmatrix}
z_{i-1}\times(o_n-o_{i-1})\\
z_{i-1}
\end{bmatrix}
}
$$

for a revolute joint.

This formula is extremely important.

You should understand the geometry.

A revolute joint causes the end effector to move tangentially around the joint axis.

The tangential velocity is:

$$
v=\omega\times r
$$

Here:

$$
\omega=z_{i-1}\dot q_i
$$

and:

$$
r=o_n-o_{i-1}
$$

So:

$$
v
=
z_{i-1}
\times
(o_n-o_{i-1})
\dot q_i
$$

Hence the Jacobian column.

---

## 48–52 min — Geometric Jacobian for a Prismatic Joint

For a prismatic joint, the motion is simpler.

The joint translates along:

$$
z_{i-1}
$$

Therefore the linear velocity contribution is:

$$
\boxed{
J_{v_i}=z_{i-1}
}
$$

and the angular contribution is:

$$
\boxed{
J_{\omega_i}=0
}
$$

So:

$$
\boxed{
J_i
=
\begin{bmatrix}
z_{i-1}\\
0
\end{bmatrix}
}
$$

for a prismatic joint.

Therefore, the geometric Jacobian can be built column by column directly from the robot geometry.

---

## 52–57 min — General Geometric Jacobian

For an $n$-joint robot:

$$
J=
\begin{bmatrix}
J_v\\
J_\omega
\end{bmatrix}
$$

where:

$$
J_v\in\mathbb{R}^{3\times n}
$$

and:

$$
J_\omega\in\mathbb{R}^{3\times n}
$$

For each revolute joint:

$$
J_i
=
\begin{bmatrix}
z_{i-1}\times(o_n-o_{i-1})\\
z_{i-1}
\end{bmatrix}
$$

For each prismatic joint:

$$
J_i
=
\begin{bmatrix}
z_{i-1}\\
0
\end{bmatrix}
$$

Then:

$$
\boxed{
\begin{bmatrix}
v\\
\omega
\end{bmatrix}
=
J(q)\dot q
}
$$

This method is often easier than differentiating a complicated full forward-kinematics expression.

---

## 57–62 min — Analytical Jacobian vs Geometric Jacobian

There are two Jacobians commonly discussed in robotics.

The first is the **geometric Jacobian**:

$$
\begin{bmatrix}
v\\
\omega
\end{bmatrix}
=
J_g(q)\dot q
$$

The second is the **analytical Jacobian**.

Suppose orientation is represented by parameters:

$$
\phi
=
\begin{bmatrix}
\phi_1\\
\phi_2\\
\phi_3
\end{bmatrix}
$$

Then:

$$
\dot x_a
=
\begin{bmatrix}
\dot p\\
\dot\phi
\end{bmatrix}
=
J_a(q)\dot q
$$

The angular velocity $\omega$ is generally not equal directly to Euler-angle rates.

Instead:

$$
\omega
=
E(\phi)\dot\phi
$$

So the geometric and analytical Jacobians are related but not identical.

This distinction becomes important when using Euler angles or roll-pitch-yaw angles.

---

## 62–67 min — Inverse Velocity Kinematics

Forward velocity kinematics is:

$$
\dot x=J\dot q
$$

Now suppose the desired Cartesian velocity is known.

We want:

$$
\dot q
$$

If $J$ is square and nonsingular:

$$
\boxed{
\dot q=J^{-1}\dot x
}
$$

This is inverse velocity kinematics.

It is used in:

- Cartesian trajectory tracking;
- teleoperation;
- resolved-rate control;
- visual servoing.

For example, if we want the robot tool to move with constant Cartesian velocity:

$$
v_d=
\begin{bmatrix}
0.1\\
0\\
0
\end{bmatrix}
\text{ m/s}
$$

we can calculate the required joint velocities using the inverse Jacobian.

---

## 67–73 min — Singularities from the Jacobian

Now we reach one of the most important consequences of the Jacobian.

A singularity occurs when the Jacobian loses rank.

For a square Jacobian:

$$
\boxed{
\det J=0
}
$$

At such a configuration:

$$
J^{-1}
$$

does not exist.

For the 2R planar robot:

$$
J=
\begin{bmatrix}
-L_1s_1-L_2s_{12} & -L_2s_{12}\\
L_1c_1+L_2c_{12} & L_2c_{12}
\end{bmatrix}
$$

Its determinant is:

$$
\det J
=
L_1L_2\sin\theta_2
$$

Therefore singularities occur when:

$$
\sin\theta_2=0
$$

so:

$$
\boxed{
\theta_2=0
}
$$

or

$$
\boxed{
\theta_2=\pi
}
$$

Physically, these correspond to the two links becoming collinear.

At that configuration, the robot loses one instantaneous motion direction.

---

## 73–78 min — Physical Meaning of a Singularity

Let us think physically.

If the two links are completely stretched out, the end effector cannot produce arbitrary velocity in every planar direction using finite joint velocities.

One direction becomes difficult or impossible instantaneously.

Near the singularity:

$$
\det J\approx0
$$

The inverse:

$$
J^{-1}
$$

contains very large terms.

Therefore, a small desired Cartesian velocity can require very large joint velocities.

This is called velocity amplification.

That is why robot controllers must treat singularities carefully.

---

## 78–83 min — Redundant Robots and the Pseudoinverse

Suppose the robot has more joints than required for the task.

For example:

$$
n=7
$$

but task dimension is:

$$
m=6
$$

Then:

$$
J\in\mathbb{R}^{6\times7}
$$

and $J$ is not square.

We cannot use a normal inverse.

Instead, we use the Moore-Penrose pseudoinverse:

$$
\boxed{
\dot q
=
J^\dagger\dot x
}
$$

If $J$ has full row rank:

$$
J^\dagger
=
J^T(JJ^T)^{-1}
$$

This produces the minimum-norm joint velocity solution.

In other words, among all possible joint velocities that achieve the desired task velocity, it chooses one with relatively small joint-speed magnitude.

---

## 83–87 min — Null-Space Motion

For a redundant robot, the general velocity solution is:

$$
\boxed{
\dot q
=
J^\dagger\dot x
+
(I-J^\dagger J)z
}
$$

The first term performs the main Cartesian task.

The second term is a null-space motion.

Why is it called null-space motion?

Because:

$$
J(I-J^\dagger J)z=0
$$

So this joint motion does not affect the commanded end-effector velocity.

This is very useful.

We can use the secondary motion to:

- avoid joint limits;
- avoid obstacles;
- improve manipulability;
- reduce energy;
- optimize posture.

This is one of the major benefits of redundant robots.

---

## 87–91 min — Damped Least Squares Near Singularities

The pseudoinverse can become unstable near singularities.

A common practical method is the damped least-squares inverse:

$$
\boxed{
J^\#
=
J^T
(JJ^T+\lambda^2I)^{-1}
}
$$

where:

$$
\lambda>0
$$

is the damping factor.

Then:

$$
\dot q
=
J^\#\dot x
$$

This method reduces excessive joint velocities near singularities.

The trade-off is that the desired Cartesian velocity may not be followed exactly.

So we trade:

$$
\text{exact tracking}
$$

for:

$$
\text{numerical robustness}
$$

This is a common engineering compromise.

---

## 91–95 min — Manipulability

The Jacobian also tells us how easily a robot can move in different directions.

One important measure is Yoshikawa's manipulability:

$$
\boxed{
w(q)
=
\sqrt{
\det(JJ^T)
}
}
$$

When:

$$
w\rightarrow0
$$

the robot approaches a singularity.

Large manipulability generally indicates that the robot has good velocity capability in multiple Cartesian directions.

This concept is useful for:

- posture optimization;
- trajectory planning;
- redundancy resolution.

A robot may reach a point in several different postures.

We may prefer the posture with better manipulability.

---

## 95–100 min — Velocity Ellipsoid

Another way to understand the Jacobian is through the velocity ellipsoid.

Suppose joint velocities are bounded by:

$$
\dot q^T\dot q\le1
$$

Since:

$$
\dot x=J\dot q
$$

the possible Cartesian velocities form an ellipsoid.

The long axes of the ellipsoid represent directions where the robot can move quickly.

The short axes represent directions where motion requires larger joint speeds.

Near a singularity, one ellipsoid axis shrinks toward zero.

That means motion capability in that Cartesian direction is lost.

This gives a geometric interpretation of singularity and manipulability.

---

## 100–104 min — Static Force Relationship

The Jacobian is not only about velocity.

It also relates Cartesian forces to joint torques.

Using virtual work:

$$
\tau^T\delta q
=
F^T\delta x
$$

and since:

$$
\delta x=J\delta q
$$

we get:

$$
\tau^T\delta q
=
F^TJ\delta q
$$

Therefore:

$$
\boxed{
\tau=J^TF
}
$$

This is another fundamental robotics equation.

It connects:

$$
\boxed{
\text{Cartesian Force}
\rightarrow
\text{Joint Torque}
}
$$

So the Jacobian links both:

$$
\text{velocity}
$$

and:

$$
\text{force}
$$

This will become very important later in force control.

---

## 104–108 min — Numerical Illustration

Consider the 2R robot with:

$$
L_1=1\text{ m}
$$

$$
L_2=0.8\text{ m}
$$

and:

$$
\theta_1=30^\circ
$$

$$
\theta_2=60^\circ
$$

Then:

$$
\theta_1+\theta_2=90^\circ
$$

Using:

$$
\sin30^\circ=0.5
$$

$$
\cos30^\circ=0.866
$$

$$
\sin90^\circ=1
$$

$$
\cos90^\circ=0
$$

the Jacobian becomes:

$$
J=
\begin{bmatrix}
-1(0.5)-0.8(1) & -0.8(1)\\
1(0.866)+0.8(0) & 0.8(0)
\end{bmatrix}
$$

So:

$$
J=
\begin{bmatrix}
-1.3 & -0.8\\
0.866 & 0
\end{bmatrix}
$$

Suppose:

$$
\dot\theta_1=0.5\text{ rad/s}
$$

$$
\dot\theta_2=-0.2\text{ rad/s}
$$

Then:

$$
\begin{bmatrix}
\dot x\\
\dot y
\end{bmatrix}
=
\begin{bmatrix}
-1.3 & -0.8\\
0.866 & 0
\end{bmatrix}
\begin{bmatrix}
0.5\\
-0.2
\end{bmatrix}
$$

Therefore:

$$
\dot x
=
-1.3(0.5)-0.8(-0.2)
$$

$$
\dot x=-0.65+0.16=-0.49\text{ m/s}
$$

and:

$$
\dot y
=
0.866(0.5)
$$

$$
\dot y
=
0.433\text{ m/s}
$$

So the end effector moves approximately:

$$
\boxed{
v=
\begin{bmatrix}
-0.49\\
0.433
\end{bmatrix}
\text{ m/s}
}
$$

---

## 108–112 min — Common Student Mistakes

Let us discuss common errors.

### Mistake 1: confusing position kinematics and velocity kinematics

Forward position kinematics gives:

$$
x=f(q)
$$

Velocity kinematics gives:

$$
\dot x=J(q)\dot q
$$

They are related but not identical.

### Mistake 2: treating $J$ as constant

The Jacobian depends on robot configuration.

So:

$$
J=J(q)
$$

### Mistake 3: using $J^{-1}$ without checking singularity

Always verify that the Jacobian is invertible.

### Mistake 4: forgetting angular velocity

For 3D rigid-body motion, the end-effector velocity has both linear and angular components.

### Mistake 5: confusing Euler-angle rates with angular velocity

In general:

$$
\omega\neq\dot\phi
$$

### Mistake 6: ignoring units

Joint velocities may be:

- rad/s for revolute joints;
- m/s for prismatic joints.

Jacobian columns therefore can have different physical units.

---

## 112–115 min — Summary and Review Questions

Let us summarize today's lecture.

The fundamental velocity relationship is:

$$
\boxed{
\dot x=J(q)\dot q
}
$$

For a general rigid-body task:

$$
\boxed{
\begin{bmatrix}
v\\
\omega
\end{bmatrix}
=
J(q)\dot q
}
$$

For a revolute joint:

$$
\boxed{
J_i
=
\begin{bmatrix}
z_{i-1}\times(o_n-o_{i-1})\\
z_{i-1}
\end{bmatrix}
}
$$

For a prismatic joint:

$$
\boxed{
J_i
=
\begin{bmatrix}
z_{i-1}\\
0
\end{bmatrix}
}
$$

If the Jacobian is square and nonsingular:

$$
\boxed{
\dot q=J^{-1}\dot x
}
$$

For redundant robots:

$$
\boxed{
\dot q=J^\dagger\dot x
}
$$

A general redundant solution is:

$$
\boxed{
\dot q
=
J^\dagger\dot x
+
(I-J^\dagger J)z
}
$$

Singularities occur when the Jacobian loses rank.

For square Jacobians:

$$
\boxed{
\det J=0
}
$$

The force relationship is:

$$
\boxed{
\tau=J^TF
}
$$

The Jacobian therefore connects:

$$
\boxed{
\text{Motion}
+
\text{Force}
}
$$

Please review these questions:

1. What is the physical meaning of the Jacobian?
2. How is the Jacobian obtained from forward kinematics?
3. What does each column of the Jacobian represent?
4. What is the difference between linear velocity and angular velocity?
5. How is the geometric Jacobian column derived for a revolute joint?
6. How is it derived for a prismatic joint?
7. What is the difference between geometric and analytical Jacobians?
8. What is inverse velocity kinematics?
9. Why does $J^{-1}$ fail at singularities?
10. What is the physical meaning of Jacobian rank loss?
11. What is the pseudoinverse?
12. What is null-space motion?
13. How can redundancy be used beneficially?
14. What is damped least squares?
15. What is manipulability?
16. What is a velocity ellipsoid?
17. How does the Jacobian relate Cartesian forces to joint torques?

In the next section, **3-6. Newton-Euler Dynamics**, we will move from purely geometric motion to forces and torques and derive the robot dynamic equation:

$$
\boxed{
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
}
$$

using Newton's law for translation and Euler's law for rotation.

## Prompt:
9/26/2026, 2:36:34 AM

next question, in more detail.

## Prompt:
9/26/2026, 2:47:42 AM

next question, in more detail.

## Response:
9/26/2026, 2:47:46 AM

# Section 3-6. Newton–Euler Dynamics

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

Until now, our discussion in Chapter 3 has focused mainly on **kinematics**.

Kinematics tells us how a robot moves.

We studied:

$$
q
\rightarrow
x
$$

for forward kinematics,

$$
x
\rightarrow
q
$$

for inverse kinematics,

and

$$
\dot x
=
J(q)\dot q
$$

for velocity kinematics.

But kinematics does not tell us what forces or torques are required to generate that motion.

Today we begin **robot dynamics**.

Our first dynamics method is the **Newton–Euler formulation**.

The main question is:

> If the desired joint position, velocity, and acceleration are known, what joint torques are required?

The general robot dynamic equation is

$$
\boxed{
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
+
\tau_{\text{ext}}
}
$$

where:

- $q$: joint position vector;
- $\dot q$: joint velocity vector;
- $\ddot q$: joint acceleration vector;
- $M(q)$: inertia matrix;
- $C(q,\dot q)\dot q$: Coriolis and centrifugal effects;
- $g(q)$: gravity torque;
- $\tau_f$: friction;
- $\tau_{\text{ext}}$: torque caused by external forces.

Today, we will study how Newton's and Euler's equations can be applied systematically to every link in a robot.

By the end of the lecture, you should understand:

1. the difference between kinematics and dynamics;
2. linear and rotational dynamics of a rigid body;
3. link mass and inertia;
4. Newton's force equation;
5. Euler's rotational equation;
6. forward recursion in a serial robot;
7. backward recursion;
8. how joint torques are obtained;
9. the structure of the robot dynamic equation;
10. why Newton–Euler is computationally efficient.

---

# 5–10 min — What Is Robot Dynamics?

Let us begin with the distinction between kinematics and dynamics.

Suppose we know that a robot joint should move from

$$
q_1=0^\circ
$$

to

$$
q_1=60^\circ
$$

in one second.

Kinematics can tell us:

- joint position;
- velocity;
- acceleration;
- end-effector trajectory.

But it does not tell us how large the motor torque must be.

That requires dynamics.

The simplest rotational dynamic relationship is:

$$
\boxed{
\tau=I\alpha
}
$$

where:

- $\tau$ is torque;
- $I$ is rotational inertia;
- $\alpha$ is angular acceleration.

For a robot link, however, the situation is more complicated because:

- links are connected;
- each link moves because of previous joints;
- gravity acts on every link;
- angular and linear accelerations are coupled;
- Coriolis and centrifugal effects appear.

Therefore, the torque at one joint depends on the motion of several links.

That is why multi-link robot dynamics requires a systematic method.

---

# 10–15 min — Newton's Equation for Translation

Newton's second law states:

$$
\boxed{
F=ma
}
$$

For a rigid body, we usually apply this equation to the center of mass.

For link $i$:

$$
\boxed{
F_i=m_i a_{c_i}
}
$$

where:

- $F_i$: resultant force acting on the link;
- $m_i$: link mass;
- $a_{c_i}$: linear acceleration of its center of mass.

This equation describes translation.

If gravity is included in the acceleration convention, gravity can be handled efficiently in recursive robot dynamics.

For example, if a mass of

$$
m=10\text{ kg}
$$

has acceleration

$$
a=2\text{ m/s}^2
$$

then:

$$
F=20\text{ N}
$$

But if the link is part of a robot arm, we also have to account for the reaction forces from neighboring links.

---

# 15–21 min — Euler's Equation for Rotation

Newton's equation is not enough because robot links also rotate.

For rotational motion we use Euler's equation.

For a rigid body expressed about its center of mass:

$$
\boxed{
N
=
I\dot\omega
+
\omega\times(I\omega)
}
$$

where:

- $N$: resultant moment;
- $I$: inertia tensor;
- $\omega$: angular velocity;
- $\dot\omega$: angular acceleration.

The first term:

$$
I\dot\omega
$$

is the rotational equivalent of $ma$.

The second term:

$$
\omega\times(I\omega)
$$

appears because the rigid body may rotate about multiple axes.

For simple rotation about one principal axis, Euler's equation reduces approximately to:

$$
\tau=I\alpha
$$

But for a general robot link, the full vector form is needed.

---

# 21–26 min — Mass Center and Inertia Tensor

Each robot link must have several dynamic parameters.

At minimum, we need:

- link mass $m_i$;
- center-of-mass location $r_{c_i}$;
- inertia tensor $I_i$.

The inertia tensor has the form:

$$
I_i
=
\begin{bmatrix}
I_{xx}&-I_{xy}&-I_{xz}\\
-I_{xy}&I_{yy}&-I_{yz}\\
-I_{xz}&-I_{yz}&I_{zz}
\end{bmatrix}
$$

If the body-fixed coordinate axes are aligned with the principal inertia axes, this becomes diagonal:

$$
I_i
=
\begin{bmatrix}
I_{xx}&0&0\\
0&I_{yy}&0\\
0&0&I_{zz}
\end{bmatrix}
$$

The inertia tensor is the rotational equivalent of mass.

Mass resists linear acceleration.

Rotational inertia resists angular acceleration.

This means that two links with equal mass can require very different torques if their mass distributions are different.

---

# 26–31 min — Why Mass Distribution Matters

Consider two objects with the same mass.

One has its mass concentrated near the rotational axis.

The other has its mass concentrated far from the axis.

Which requires more torque to accelerate rotationally?

The second one.

Why?

Because rotational inertia grows strongly with distance from the axis.

For a point mass:

$$
I=mr^2
$$

So if the distance doubles:

$$
r\rightarrow2r
$$

then:

$$
I\rightarrow4I
$$

This is why robot designers try to keep heavy components close to the base.

Motors for distal joints are often designed to minimize mass far from the shoulder.

Reducing distal mass can greatly improve dynamic performance.

---

# 31–36 min — Principle of the Newton–Euler Algorithm

The Newton–Euler method uses two recursive passes through the robot.

The first is the **forward recursion**.

We move from the base toward the end effector and calculate:

- angular velocity;
- angular acceleration;
- linear acceleration;
- center-of-mass acceleration.

Symbolically:

$$
\boxed{
\text{Base}
\rightarrow
\text{Joint 1}
\rightarrow
\text{Joint 2}
\rightarrow
\cdots
\rightarrow
\text{End Effector}
}
$$

The second is the **backward recursion**.

We move from the end effector back toward the base and calculate:

- link forces;
- link moments;
- joint torques.

Symbolically:

$$
\boxed{
\text{End Effector}
\rightarrow
\cdots
\rightarrow
\text{Joint 2}
\rightarrow
\text{Joint 1}
\rightarrow
\text{Base}
}
$$

This two-pass structure is the central idea of recursive Newton–Euler dynamics.

---

# 36–42 min — Forward Recursion: Angular Velocity

For a revolute joint $i$, angular velocity is accumulated from the previous link.

A common recursive expression is:

$$
\boxed{
{}^{i}\omega_i
=
{}^{i}R_{i-1}
{}^{i-1}\omega_{i-1}
+
z_i\dot q_i
}
$$

The first term represents the previous link's angular velocity expressed in the current frame.

The second term is the angular velocity added by joint $i$.

For a prismatic joint, the joint itself does not add angular velocity, so:

$$
{}^{i}\omega_i
=
{}^{i}R_{i-1}
{}^{i-1}\omega_{i-1}
$$

This illustrates an important point:

Every downstream link inherits the motion of upstream joints.

---

# 42–47 min — Forward Recursion: Angular Acceleration

For a revolute joint:

$$
{}^{i}\dot\omega_i
=
{}^{i}R_{i-1}
{}^{i-1}\dot\omega_{i-1}
+
z_i\ddot q_i
+
{}^{i}\omega_i\times z_i\dot q_i
$$

Conceptually, this contains:

1. angular acceleration inherited from the previous link;
2. angular acceleration generated by the current joint;
3. a coupling term caused by the moving coordinate frame.

This third term is related to Coriolis-type effects.

In planar robots, the vector equations often simplify considerably.

But for general spatial robots, the complete vector formulation is necessary.

---

# 47–51 min — Linear Acceleration of a Link Origin

Now consider the origin of frame $i$.

If its position relative to frame $i-1$ is represented by $p_i$, its acceleration contains:

- acceleration of the previous origin;
- tangential acceleration;
- centripetal acceleration.

A typical recursive form is:

$$
a_i
=
a_{i-1}
+
\dot\omega_{i-1}\times p_i
+
\omega_{i-1}
\times
(\omega_{i-1}\times p_i)
$$

after expressing all quantities consistently in one frame.

The term:

$$
\dot\omega\times p
$$

is the tangential acceleration.

The term:

$$
\omega\times(\omega\times p)
$$

is centripetal acceleration.

So even if joint acceleration is zero, a rotating link can still have nonzero linear acceleration.

---

# 51–55 min — Center-of-Mass Acceleration

The force equation must be applied at the link center of mass.

If the center-of-mass vector relative to the link origin is:

$$
r_{c_i}
$$

then:

$$
\boxed{
a_{c_i}
=
a_i
+
\dot\omega_i\times r_{c_i}
+
\omega_i\times(\omega_i\times r_{c_i})
}
$$

This is one of the most important expressions in the forward recursion.

Once $a_{c_i}$ is known, Newton's equation gives:

$$
\boxed{
F_i=m_i a_{c_i}
}
$$

This is the inertial force required for the link's translational motion.

---

# 55–59 min — Link Rotational Moment

Now apply Euler's equation.

For link $i$:

$$
\boxed{
N_i
=
I_i\dot\omega_i
+
\omega_i\times(I_i\omega_i)
}
$$

This gives the dynamic moment required for the rotational motion of the link.

So after the forward recursion, for every link we know:

$$
F_i
$$

and

$$
N_i
$$

These represent the inertial effects that must ultimately be supported by the robot joints.

Now we begin the backward recursion.

---

# 59–64 min — Backward Recursion: Forces

During backward recursion, forces from the distal links are transmitted toward the base.

For link $i$, a simplified force balance has the form:

$$
\boxed{
f_i
=
F_i
+
R_{i}^{i+1}f_{i+1}
}
$$

where $f_{i+1}$ is the force transmitted from the next link.

Interpret this physically.

Joint $i$ must support:

- the inertial force of link $i$;
- all forces required by links downstream.

This explains why proximal joints, especially shoulder joints, often require much larger torque than wrist joints.

---

# 64–68 min — Backward Recursion: Moments

Moment balance includes:

- inertial moment of the current link;
- moment transmitted from the next link;
- moments caused by forces acting with lever arms.

A generic form is:

$$
n_i
=
N_i
+
R_i^{i+1}n_{i+1}
+
r_{c_i}\times F_i
+
p_{i+1}\times
\left(
R_i^{i+1}f_{i+1}
\right)
$$

The precise notation depends on the chosen coordinate-frame convention, but the physical meaning is the same.

Moments arise from:

- rotational inertia;
- downstream link moments;
- force times lever arm.

Finally, we extract the joint effort.

For a revolute joint:

$$
\boxed{
\tau_i=n_i^Tz_i
}
$$

For a prismatic joint:

$$
\boxed{
F_i^{\text{joint}}=f_i^Tz_i
}
$$

So the joint effort is the projection of the transmitted force or moment onto the joint axis.

---

# 68–73 min — Gravity in the Newton–Euler Method

Gravity can be included elegantly in the recursion.

Instead of adding a separate gravitational force for every link, we initialize the base linear acceleration as:

$$
\boxed{
a_0=-g
}
$$

For example, if the world $z$-axis points upward:

$$
g=
\begin{bmatrix}
0\\
0\\
-9.81
\end{bmatrix}
\text{ m/s}^2
$$

then the base acceleration used in the recursive formulation is chosen appropriately according to the sign convention.

This makes gravitational loading appear naturally in the resulting joint forces and torques.

This is one reason recursive Newton–Euler is computationally efficient.

---

# 73–79 min — Example: Single Revolute Link

Let us take a simple example.

Consider one horizontal link of:

$$
L=1\text{ m}
$$

mass:

$$
m=5\text{ kg}
$$

rotating about one end.

Assume the center of mass is located at:

$$
r_c=\frac{L}{2}=0.5\text{ m}
$$

The moment of inertia of a slender rod about its center is:

$$
I_c=\frac{1}{12}mL^2
$$

Therefore:

$$
I_c
=
\frac{1}{12}(5)(1)^2
=
0.4167\text{ kg m}^2
$$

About the joint, using the parallel-axis theorem:

$$
I_O
=
I_c+mr_c^2
$$

$$
I_O
=
0.4167+5(0.5)^2
$$

$$
I_O
=
0.4167+1.25
=
1.6667\text{ kg m}^2
$$

Suppose the joint acceleration is:

$$
\ddot q=2\text{ rad/s}^2
$$

Ignoring gravity and friction:

$$
\tau=I_O\ddot q
$$

so:

$$
\tau
=
1.6667(2)
=
3.3334\text{ N m}
$$

This is the inertial torque.

---

# 79–83 min — Adding Gravity to the Single-Link Example

Now suppose the link moves in a vertical plane.

The gravitational torque is:

$$
\tau_g
=
mgr_c\cos q
$$

depending on how $q$ is defined.

If the link is horizontal and gravity creates maximum moment:

$$
\tau_g
=
mgr_c
$$

Substituting:

$$
\tau_g
=
5(9.81)(0.5)
$$

$$
\tau_g
=
24.525\text{ N m}
$$

Compare that with the inertial torque:

$$
3.33\text{ N m}
$$

Gravity is much larger in this example.

This shows why gravity compensation is important for robot arms.

The motor torque is approximately:

$$
\tau
=
I_O\ddot q
+
mgr_c\cos q
$$

plus friction and other effects.

---

# 83–88 min — Two-Link Robot Dynamic Coupling

Now consider a 2R planar arm.

The torque at joint 1 is not determined only by joint 1.

It also depends on:

$$
q_2,\quad
\dot q_2,\quad
\ddot q_2
$$

Similarly, joint 2 torque depends partly on joint 1 motion.

The dynamic equations can be written:

$$
\boxed{
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
}
$$

For two joints:

$$
\begin{bmatrix}
\tau_1\\
\tau_2
\end{bmatrix}
=
\begin{bmatrix}
M_{11}&M_{12}\\
M_{21}&M_{22}
\end{bmatrix}
\begin{bmatrix}
\ddot q_1\\
\ddot q_2
\end{bmatrix}
+
\begin{bmatrix}
h_1\\
h_2
\end{bmatrix}
+
\begin{bmatrix}
g_1\\
g_2
\end{bmatrix}
$$

The off-diagonal terms:

$$
M_{12},\quad M_{21}
$$

represent inertial coupling.

So robot joints are dynamically coupled.

This is one major difference between robot control and simple independent motor control.

---

# 88–93 min — Coriolis and Centrifugal Effects

Let us distinguish two important velocity-dependent effects.

### Centrifugal effect

Suppose a mass rotates with angular velocity $\omega$.

The radial acceleration is:

$$
a_c=\omega^2r
$$

This produces centrifugal or centripetal dynamic effects.

### Coriolis effect

When one part moves relative to another rotating coordinate frame, an acceleration term appears:

$$
\boxed{
a_{\text{cor}}=2\omega\times v_r
}
$$

In multi-joint robots, these effects produce torque terms that depend on joint velocities.

They are grouped into:

$$
\boxed{
C(q,\dot q)\dot q
}
$$

These effects become more important at high robot speed.

At low speed, gravity and friction may dominate.

At high speed, velocity-dependent terms can become significant.

---

# 93–97 min — Friction

Real robot joints contain friction.

A simple friction model is:

$$
\boxed{
\tau_f
=
B\dot q
+
\tau_c\operatorname{sgn}(\dot q)
}
$$

where:

- $B\dot q$: viscous friction;
- $\tau_c$: Coulomb friction.

More advanced models may include:

- static friction;
- Stribeck effect;
- gearbox friction;
- temperature dependence.

Friction is difficult to model perfectly.

In precision control, friction compensation can significantly improve tracking at low velocities.

---

# 97–101 min — External Forces and the Jacobian

Suppose an external force acts at the robot end effector:

$$
F_{\text{ext}}
$$

From velocity kinematics, we previously derived:

$$
\boxed{
\tau_{\text{ext}}
=
J^T(q)F_{\text{ext}}
}
$$

Therefore, the complete dynamic equation may be written:

$$
\boxed{
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
+
J^TF_{\text{ext}}
}
$$

This equation connects the previous kinematics section to robot dynamics.

Later, in force control, this relationship becomes extremely important.

---

# 101–105 min — Inverse Dynamics

Newton–Euler dynamics is commonly used for **inverse dynamics**.

Inverse dynamics asks:

Given

$$
q,\quad
\dot q,\quad
\ddot q
$$

find:

$$
\tau
$$

So:

$$
\boxed{
(q,\dot q,\ddot q)
\rightarrow
\tau
}
$$

This is particularly useful for control.

Suppose the trajectory planner generates:

$$
q_d(t),\quad
\dot q_d(t),\quad
\ddot q_d(t)
$$

Then the dynamic model can estimate the torque required to produce that motion.

This leads directly to inverse-dynamics or computed-torque control in Chapter 5.

---

# 105–109 min — Forward Dynamics

The opposite problem is **forward dynamics**.

Given:

$$
q,\quad
\dot q,\quad
\tau
$$

we calculate:

$$
\ddot q
$$

Starting from:

$$
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
$$

we solve:

$$
\boxed{
\ddot q
=
M^{-1}(q)
\left[
\tau
-
C(q,\dot q)\dot q
-
g(q)
\right]
}
$$

Forward dynamics is important for:

- simulation;
- virtual prototyping;
- physics engines;
- controller testing.

So remember:

$$
\boxed{
\text{Inverse Dynamics: motion }\rightarrow\text{ torque}
}
$$

$$
\boxed{
\text{Forward Dynamics: torque }\rightarrow\text{ motion}
}
$$

---

# 109–113 min — Why Newton–Euler Is Efficient

One major advantage of the Newton–Euler method is computational efficiency.

If implemented recursively, the calculation grows approximately linearly with the number of links.

Conceptually:

$$
\boxed{
O(n)
}
$$

for an $n$-link serial manipulator.

This makes Newton–Euler attractive for real-time robot control.

The method also has a clear physical interpretation:

- move outward to determine motion;
- move inward to determine forces and torques.

This is why many robotics textbooks and robot control systems use recursive Newton–Euler algorithms.

---

# 113–117 min — Newton–Euler Algorithm: Compact Summary

Let us summarize the algorithm.

### Step 1 — Initialize the base

Specify:

$$
\omega_0,\quad
\dot\omega_0,\quad
a_0
$$

For a stationary base:

$$
\omega_0=0
$$

$$
\dot\omega_0=0
$$

and gravity is included through $a_0$.

### Step 2 — Forward recursion

For each link, calculate:

$$
\omega_i
$$

$$
\dot\omega_i
$$

$$
a_i
$$

$$
a_{c_i}
$$

Then calculate:

$$
F_i=m_ia_{c_i}
$$

and:

$$
N_i
=
I_i\dot\omega_i
+
\omega_i\times(I_i\omega_i)
$$

### Step 3 — Initialize end-effector loads

Specify external force and moment if present.

### Step 4 — Backward recursion

Calculate:

$$
f_i
$$

and:

$$
n_i
$$

from the end effector toward the base.

### Step 5 — Extract joint efforts

For revolute joints:

$$
\tau_i=z_i^Tn_i
$$

For prismatic joints:

$$
F_i=z_i^Tf_i
$$

That is the recursive Newton–Euler procedure.

---

# 117–121 min — Common Student Mistakes

Several mistakes occur frequently.

### Mistake 1: forgetting coordinate frames

All vectors in an equation must be expressed in compatible frames.

### Mistake 2: neglecting the center of mass

Newton's force equation should normally be applied at the link center of mass.

### Mistake 3: confusing mass and inertia

Mass affects linear motion.

Inertia affects rotational motion.

### Mistake 4: forgetting gravity

Even a stationary robot can require significant motor torque because of gravity.

### Mistake 5: ignoring dynamic coupling

Joint torque does not generally depend only on its own joint acceleration.

### Mistake 6: forgetting the gyroscopic term

The rotational equation is not always simply:

$$
N=I\dot\omega
$$

The complete relation includes:

$$
\omega\times(I\omega)
$$

### Mistake 7: sign errors during backward recursion

Force and moment directions must follow a consistent convention.

---

# 121–125 min — Engineering Interpretation

What should you remember as engineers?

The robot motor does not only move its own joint.

A proximal motor may have to accelerate:

- its own link;
- all downstream links;
- all downstream motors;
- the payload.

Therefore, the base and shoulder joints usually experience the largest torque requirements.

This is why a typical industrial robot has:

- very large reducers and motors near the base;
- smaller actuators near the wrist.

This design reduces distal inertia.

So dynamics is not just mathematics.

It directly influences mechanical architecture.

---

# 125–130 min — Summary and Review Questions

Let us summarize today's lecture.

Newton's equation for translation is:

$$
\boxed{
F=ma
}
$$

Euler's equation for rotation is:

$$
\boxed{
N
=
I\dot\omega
+
\omega\times(I\omega)
}
$$

The Newton–Euler robot algorithm has two passes:

$$
\boxed{
\text{Forward Recursion: Motion}
}
$$

and:

$$
\boxed{
\text{Backward Recursion: Force and Torque}
}
$$

The general dynamic equation is:

$$
\boxed{
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
+
J^TF_{\text{ext}}
}
$$

The principal terms are:

$$
M(q)\ddot q
$$

for inertia,

$$
C(q,\dot q)\dot q
$$

for Coriolis and centrifugal effects,

$$
g(q)
$$

for gravity,

and:

$$
\tau_f
$$

for friction.

Inverse dynamics computes:

$$
\boxed{
(q,\dot q,\ddot q)\rightarrow\tau
}
$$

while forward dynamics computes:

$$
\boxed{
(q,\dot q,\tau)\rightarrow\ddot q
}
$$

The main idea to remember is:

$$
\boxed{
\text{Motion propagates outward; forces and moments propagate inward.}
}
$$

For review, consider these questions:

1. What is the difference between kinematics and dynamics?
2. Why must robot link mass distribution be considered, not only total mass?
3. What is the meaning of the inertia tensor?
4. What does Newton's equation calculate?
5. What does Euler's equation calculate?
6. Why does Newton–Euler use a forward recursion?
7. Why does it use a backward recursion?
8. How is gravity included in recursive Newton–Euler dynamics?
9. Why do proximal robot joints generally require larger torque?
10. What is dynamic coupling?
11. What are Coriolis and centrifugal terms?
12. How does friction enter the dynamic equation?
13. How are external Cartesian forces converted to joint torques?
14. What is inverse dynamics?
15. What is forward dynamics?
16. Why is Newton–Euler computationally attractive for real-time robot control?

In the next section, **3-7. Lagrangian Dynamics**, we will derive the same robot dynamic structure from an energy viewpoint:

$$
\boxed{
\frac{d}{dt}
\left(
\frac{\partial L}{\partial \dot q_i}
\right)
-
\frac{\partial L}{\partial q_i}
=
\tau_i
}
$$

where:

$$
\boxed{
L=K-P
}
$$

is the Lagrangian, $K$ is kinetic energy, and $P$ is potential energy.

## Prompt:
9/26/2026, 2:52:07 AM

next question, in more detail.

## Response:
9/26/2026, 2:52:07 AM

# Section 3-7. Lagrangian Dynamics

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous section, we studied robot dynamics using the **Newton–Euler method**.

That method starts from forces and moments and applies:

$$
F=ma
$$

and

$$
N=I\dot\omega+\omega\times(I\omega)
$$

link by link.

Today, we study a different and very elegant approach:

**Lagrangian dynamics.**

The Lagrangian method does not begin by balancing every internal force and moment.

Instead, it begins with **energy**.

The key idea is:

$$
\boxed{
L=K-P
}
$$

where

- $L$ is the Lagrangian;
- $K$ is kinetic energy;
- $P$ is potential energy.

Then for each generalized coordinate $q_i$,

$$
\boxed{
\frac{d}{dt}
\left(
\frac{\partial L}{\partial \dot q_i}
\right)
-
\frac{\partial L}{\partial q_i}
=
\tau_i
}
$$

This equation is one of the most important equations in analytical mechanics.

For robotics, it gives the same general dynamic structure:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
}
$$

The Newton–Euler and Lagrangian methods describe the same physics.

But they organize the calculation differently.

By the end of today's lecture, you should understand:

1. generalized coordinates;
2. kinetic energy;
3. potential energy;
4. the Lagrangian;
5. the Euler–Lagrange equation;
6. how to derive robot dynamics from energy;
7. the inertia matrix;
8. Coriolis and centrifugal terms;
9. gravity terms;
10. the relation between Lagrangian and Newton–Euler dynamics.

---

## 5–10 min — Why Use the Lagrangian Method?

Let us begin with a practical question.

Why do we need another dynamics method?

The Newton–Euler method is already correct and efficient.

The answer is that the Lagrangian method has several advantages.

First, it avoids calculating many internal constraint forces.

Second, it works naturally with generalized coordinates.

Third, it reveals the mathematical structure of the robot dynamics clearly.

Fourth, it is very useful for control theory.

In control, we often want the model in the form:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
$$

The Lagrangian method gives this structure naturally.

So, conceptually:

$$
\boxed{
\text{Newton–Euler}
\rightarrow
\text{Force and moment viewpoint}
}
$$

$$
\boxed{
\text{Lagrange}
\rightarrow
\text{Energy viewpoint}
}
$$

---

## 10–15 min — Generalized Coordinates

In Lagrangian mechanics, we describe the system using **generalized coordinates**.

For a robot, the obvious generalized coordinates are the joint variables:

$$
q=
\begin{bmatrix}
q_1\\
q_2\\
\vdots\\
q_n
\end{bmatrix}
$$

For a revolute joint:

$$
q_i=\theta_i
$$

For a prismatic joint:

$$
q_i=d_i
$$

The corresponding generalized velocities are:

$$
\dot q=
\begin{bmatrix}
\dot q_1\\
\dot q_2\\
\vdots\\
\dot q_n
\end{bmatrix}
$$

and accelerations are:

$$
\ddot q=
\begin{bmatrix}
\ddot q_1\\
\ddot q_2\\
\vdots\\
\ddot q_n
\end{bmatrix}
$$

The generalized forces associated with the coordinates are:

$$
\tau=
\begin{bmatrix}
\tau_1\\
\tau_2\\
\vdots\\
\tau_n
\end{bmatrix}
$$

For a revolute joint, $\tau_i$ is torque.

For a prismatic joint, it is force.

---

## 15–20 min — Kinetic Energy

Now let us define kinetic energy.

For a particle:

$$
K=\frac{1}{2}mv^2
$$

For a rigid body, there are two parts:

1. translational kinetic energy;
2. rotational kinetic energy.

For link $i$:

$$
\boxed{
K_i
=
\frac{1}{2}m_i v_{c_i}^T v_{c_i}
+
\frac{1}{2}\omega_i^T I_i\omega_i
}
$$

where:

- $m_i$: mass of link $i$;
- $v_{c_i}$: velocity of its center of mass;
- $\omega_i$: angular velocity;
- $I_i$: inertia tensor.

The total kinetic energy of the robot is:

$$
\boxed{
K
=
\sum_{i=1}^{n}K_i
}
$$

Because all velocities depend on $q$ and $\dot q$, we can write:

$$
K=K(q,\dot q)
$$

---

## 20–25 min — Potential Energy

The main potential energy in robotics is usually gravitational potential energy.

For link $i$:

$$
P_i=m_i g h_i
$$

where $h_i$ is the height of the center of mass relative to a reference level.

The total potential energy is:

$$
\boxed{
P
=
\sum_{i=1}^{n}m_i g h_i
}
$$

Therefore:

$$
P=P(q)
$$

because the height of each center of mass depends on the robot configuration.

In some special robots, potential energy may also include:

- springs;
- elastic elements;
- compliant transmissions.

Then:

$$
P=P_{\text{gravity}}+P_{\text{elastic}}
$$

---

## 25–30 min — The Lagrangian

Now define:

$$
\boxed{
L(q,\dot q)=K(q,\dot q)-P(q)
}
$$

The Lagrangian is not energy itself.

It is the difference between kinetic and potential energy.

Then, for each generalized coordinate $q_i$, we apply:

$$
\boxed{
\frac{d}{dt}
\left(
\frac{\partial L}{\partial \dot q_i}
\right)
-
\frac{\partial L}{\partial q_i}
=
\tau_i
}
$$

This is the Euler–Lagrange equation.

If there are nonconservative forces such as friction, we can write:

$$
\frac{d}{dt}
\left(
\frac{\partial L}{\partial \dot q_i}
\right)
-
\frac{\partial L}{\partial q_i}
=
\tau_i-\tau_{f_i}
$$

The equation automatically produces the required dynamic terms.

---

## 30–38 min — Example 1: Single Pendulum-Type Robot Link

Let us start with a simple one-link robot rotating in a vertical plane.

Assume:

- link length $L$;
- mass $m$;
- center of mass at distance $l_c$ from the joint;
- rotational inertia about the center of mass $I_c$;
- joint angle $q$.

The center-of-mass position is:

$$
x_c=l_c\cos q
$$

$$
y_c=l_c\sin q
$$

Differentiate:

$$
\dot x_c=-l_c\sin q\,\dot q
$$

$$
\dot y_c=l_c\cos q\,\dot q
$$

Therefore:

$$
v_c^2
=
\dot x_c^2+\dot y_c^2
$$

Substituting:

$$
v_c^2
=
l_c^2\dot q^2
\left(
\sin^2 q+\cos^2 q
\right)
$$

Therefore:

$$
\boxed{
v_c^2=l_c^2\dot q^2
}
$$

The translational kinetic energy is:

$$
K_t
=
\frac{1}{2}m l_c^2\dot q^2
$$

The rotational kinetic energy is:

$$
K_r
=
\frac{1}{2}I_c\dot q^2
$$

So total kinetic energy is:

$$
\boxed{
K
=
\frac{1}{2}
\left(
I_c+m l_c^2
\right)
\dot q^2
}
$$

---

## 38–43 min — Potential Energy of the Single Link

Assume vertical coordinate is:

$$
y_c=l_c\sin q
$$

Then gravitational potential energy is:

$$
\boxed{
P
=
mgl_c\sin q
}
$$

Therefore:

$$
L
=
\frac{1}{2}
\left(
I_c+m l_c^2
\right)
\dot q^2
-
mgl_c\sin q
$$

Now apply the Euler–Lagrange equation.

First:

$$
\frac{\partial L}{\partial\dot q}
=
\left(
I_c+m l_c^2
\right)\dot q
$$

Then:

$$
\frac{d}{dt}
\left(
\frac{\partial L}{\partial\dot q}
\right)
=
\left(
I_c+m l_c^2
\right)\ddot q
$$

Next:

$$
\frac{\partial L}{\partial q}
=
-mgl_c\cos q
$$

Therefore:

$$
\left(
I_c+m l_c^2
\right)\ddot q
+
mgl_c\cos q
=
\tau
$$

So:

$$
\boxed{
\tau
=
\left(
I_c+m l_c^2
\right)\ddot q
+
mgl_c\cos q
}
$$

This is exactly what we would expect physically.

---

## 43–48 min — Interpreting the Single-Link Equation

Look at the two terms:

$$
\left(
I_c+m l_c^2
\right)\ddot q
$$

and:

$$
mgl_c\cos q
$$

The first is inertial torque.

The second is gravitational torque.

If the link is stationary:

$$
\dot q=0,\qquad
\ddot q=0
$$

then:

$$
\tau
=
mgl_c\cos q
$$

So the actuator must still provide torque to hold the link against gravity.

If the link is horizontal in the orientation where gravity has maximum lever arm:

$$
|\tau_g|=mgl_c
$$

This is an important engineering result.

---

## 48–55 min — General Kinetic Energy of a Robot

Now let us generalize.

The linear velocity of the center of mass of link $i$ can be written as:

$$
v_{c_i}
=
J_{v_i}(q)\dot q
$$

Similarly:

$$
\omega_i
=
J_{\omega_i}(q)\dot q
$$

Then:

$$
K_i
=
\frac{1}{2}m_i
\dot q^T
J_{v_i}^T
J_{v_i}
\dot q
+
\frac{1}{2}
\dot q^T
J_{\omega_i}^T
R_iI_iR_i^T
J_{\omega_i}
\dot q
$$

Summing over all links:

$$
K
=
\frac{1}{2}\dot q^T M(q)\dot q
$$

Therefore:

$$
\boxed{
K
=
\frac{1}{2}
\dot q^T
M(q)
\dot q
}
$$

This is one of the most important equations in robot dynamics.

The matrix $M(q)$ is the robot inertia matrix.

---

## 55–60 min — Inertia Matrix

The inertia matrix has the form:

$$
M(q)
=
\begin{bmatrix}
M_{11}&M_{12}&\cdots\\
M_{21}&M_{22}&\cdots\\
\vdots&\vdots&\ddots
\end{bmatrix}
$$

Important properties include:

$$
\boxed{
M(q)=M^T(q)
}
$$

So it is symmetric.

Also, for a physically valid robot:

$$
\boxed{
M(q)>0
}
$$

in the positive-definite sense.

That means:

$$
\dot q^TM(q)\dot q>0
$$

for any nonzero $\dot q$.

Physically, kinetic energy must be positive.

The diagonal terms represent effective inertia associated strongly with individual joints.

The off-diagonal terms represent inertial coupling between joints.

---

## 60–66 min — Two-Link Planar Robot: Kinetic Energy

Now let us consider a two-link planar robot.

Let:

- masses $m_1,m_2$;
- center-of-mass distances $l_{c1},l_{c2}$;
- link length $L_1$;
- inertias $I_1,I_2$;
- joint variables $q_1,q_2$.

The first center of mass is:

$$
x_{c1}=l_{c1}\cos q_1
$$

$$
y_{c1}=l_{c1}\sin q_1
$$

The second center of mass is:

$$
x_{c2}
=
L_1\cos q_1
+
l_{c2}\cos(q_1+q_2)
$$

$$
y_{c2}
=
L_1\sin q_1
+
l_{c2}\sin(q_1+q_2)
$$

Differentiate these to obtain center-of-mass velocities.

For link 1:

$$
v_{c1}^2
=
l_{c1}^2\dot q_1^2
$$

For link 2, after simplification:

$$
v_{c2}^2
=
L_1^2\dot q_1^2
+
l_{c2}^2(\dot q_1+\dot q_2)^2
+
2L_1l_{c2}\cos q_2
\dot q_1(\dot q_1+\dot q_2)
$$

This cross term is very important.

It produces dynamic coupling.

---

## 66–72 min — Two-Link Kinetic Energy and Inertia Matrix

The total kinetic energy is:

$$
K
=
\frac{1}{2}m_1v_{c1}^2
+
\frac{1}{2}I_1\dot q_1^2
+
\frac{1}{2}m_2v_{c2}^2
+
\frac{1}{2}I_2(\dot q_1+\dot q_2)^2
$$

After collecting terms:

$$
K
=
\frac{1}{2}M_{11}\dot q_1^2
+
M_{12}\dot q_1\dot q_2
+
\frac{1}{2}M_{22}\dot q_2^2
$$

where:

$$
M_{11}
=
I_1+I_2
+m_1l_{c1}^2
+m_2
\left(
L_1^2+l_{c2}^2+2L_1l_{c2}\cos q_2
\right)
$$

$$
M_{12}
=
I_2
+
m_2
\left(
l_{c2}^2
+
L_1l_{c2}\cos q_2
\right)
$$

$$
M_{22}
=
I_2+m_2l_{c2}^2
$$

and:

$$
M_{21}=M_{12}
$$

Therefore:

$$
\boxed{
M(q)=
\begin{bmatrix}
M_{11}&M_{12}\\
M_{12}&M_{22}
\end{bmatrix}
}
$$

This gives the inertia matrix directly from kinetic energy.

---

## 72–78 min — Potential Energy of the Two-Link Robot

Now calculate gravitational potential energy.

Assume upward vertical coordinate is $y$.

Then:

$$
P_1
=
m_1g l_{c1}\sin q_1
$$

and:

$$
P_2
=
m_2g
\left[
L_1\sin q_1
+
l_{c2}\sin(q_1+q_2)
\right]
$$

Therefore:

$$
\boxed{
P
=
m_1g l_{c1}\sin q_1
+
m_2g
\left[
L_1\sin q_1
+
l_{c2}\sin(q_1+q_2)
\right]
}
$$

The gravitational generalized torques are obtained from:

$$
\boxed{
g_i(q)
=
\frac{\partial P}{\partial q_i}
}
$$

So:

$$
g_1
=
m_1g l_{c1}\cos q_1
+
m_2g
\left[
L_1\cos q_1
+
l_{c2}\cos(q_1+q_2)
\right]
$$

and:

$$
g_2
=
m_2g l_{c2}\cos(q_1+q_2)
$$

---

## 78–85 min — Deriving Coriolis and Centrifugal Terms

When the Euler–Lagrange equation is applied to the kinetic energy, terms involving joint velocities appear.

For the 2R robot, define:

$$
h
=
m_2L_1l_{c2}\sin q_2
$$

Then the velocity-dependent terms commonly take the form:

$$
C(q,\dot q)\dot q
=
\begin{bmatrix}
-h(2\dot q_1\dot q_2+\dot q_2^2)\\
h\dot q_1^2
\end{bmatrix}
$$

depending on the exact sign and angle convention.

These terms are combinations of:

- Coriolis effects;
- centrifugal effects.

Notice the structure:

$$
\dot q_1\dot q_2
$$

and:

$$
\dot q_i^2
$$

These are velocity-dependent nonlinearities.

At low speed, they may be small.

At high speed, they can become important.

---

## 85–91 min — General Robot Dynamic Equation

After applying the Euler–Lagrange equation to every joint, we obtain:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
}
$$

If friction is included:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
=
\tau
}
$$

If external force acts at the end effector:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
=
\tau
-
J^TF_{\text{ext}}
}
$$

or equivalently with another sign convention,

$$
\tau
=
M\ddot q+C\dot q+g+\tau_f+J^TF_{\text{ext}}
$$

The exact sign depends on how external force direction is defined.

The important point is that the Lagrangian method leads to the same robot dynamic structure as Newton–Euler.

---

## 91–96 min — Christoffel Symbols and the $C$ Matrix

For more advanced derivations, the elements of the Coriolis matrix can be constructed from the inertia matrix using Christoffel symbols.

One common definition is:

$$
c_{ijk}
=
\frac{1}{2}
\left(
\frac{\partial M_{ij}}{\partial q_k}
+
\frac{\partial M_{ik}}{\partial q_j}
-
\frac{\partial M_{jk}}{\partial q_i}
\right)
$$

Then:

$$
C_{ij}
=
\sum_{k=1}^{n}
c_{ijk}\dot q_k
$$

This is mathematically useful because once $M(q)$ is known, the velocity-coupling terms can be systematically generated.

However, note that the matrix $C(q,\dot q)$ itself is not unique.

Different $C$ matrices can produce the same vector:

$$
C(q,\dot q)\dot q
$$

So what matters physically is the final velocity-dependent torque vector.

---

## 96–101 min — Important Structural Property

Robot dynamics have an important mathematical property.

The matrix:

$$
\dot M(q)-2C(q,\dot q)
$$

can be chosen to be skew-symmetric.

That means:

$$
x^T
\left(
\dot M-2C
\right)
x
=
0
$$

for any vector $x$.

Why is this useful?

Because it is connected to conservation of energy and stability analysis.

This property becomes extremely important in advanced robot control, especially:

- computed-torque control;
- adaptive control;
- Lyapunov stability proofs.

So the Lagrangian formulation does more than derive equations.

It reveals the mathematical structure used in control theory.

---

## 101–106 min — Energy Conservation

Suppose there is:

- no friction;
- no external force;
- no actuator input.

Then:

$$
\tau=0
$$

For a conservative robot system, total mechanical energy is:

$$
E=K+P
$$

and ideally:

$$
\boxed{
\frac{dE}{dt}=0
}
$$

So energy moves between kinetic and potential forms but total mechanical energy remains constant.

This gives us another useful validation tool.

If a simulation of an ideal frictionless robot gains or loses energy without external input, something is wrong with the model or numerical integration.

---

## 106–111 min — Newton–Euler vs Lagrangian Method

Let us compare the two methods.

### Newton–Euler

Starts from:

$$
F=ma
$$

and:

$$
N=I\dot\omega+\omega\times(I\omega)
$$

Advantages:

- computationally efficient;
- recursive;
- good for real-time inverse dynamics;
- physically intuitive in terms of forces and moments.

Disadvantages:

- derivation can involve many vectors and coordinate transformations.

### Lagrangian

Starts from:

$$
L=K-P
$$

Advantages:

- elegant;
- systematic;
- avoids many internal forces;
- exposes $M$, $C$, and $g$ clearly;
- very useful in control theory.

Disadvantages:

- symbolic algebra can become very large for many-link robots.

Therefore, in practice:

$$
\boxed{
\text{Newton–Euler is often preferred for computation}
}
$$

while:

$$
\boxed{
\text{Lagrangian form is often preferred for analysis and control derivation}
}
$$

---

## 111–116 min — Friction and Nonconservative Effects

The classical Lagrangian handles conservative forces naturally through potential energy.

But real robots have friction.

A common friction model is:

$$
\tau_f
=
B\dot q
+
\tau_c\operatorname{sgn}(\dot q)
$$

Then the dynamic equation becomes:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
B\dot q
+
\tau_c\operatorname{sgn}(\dot q)
=
\tau
$$

If a spring is present, its potential energy can be included directly.

For a linear spring:

$$
P_s
=
\frac{1}{2}kx^2
$$

For a torsional spring:

$$
P_s
=
\frac{1}{2}k_\theta(q-q_0)^2
$$

This is one reason the energy formulation is convenient for compliant robots.

---

## 116–121 min — Motor and Gearbox Dynamics

A more realistic robot model may include motor and gearbox inertia.

Suppose the motor rotor inertia is:

$$
J_m
$$

and the reduction ratio is:

$$
N
$$

The reflected motor inertia at the joint side may scale approximately as:

$$
\boxed{
J_{\text{reflected}}
=
N^2J_m
}
$$

depending on the definition of the gear ratio.

This can significantly affect robot dynamics.

So a high reduction ratio increases output torque but can also increase the apparent inertia seen at the joint.

The real robot dynamic model may therefore include:

- link inertia;
- motor inertia;
- gearbox inertia;
- friction;
- elasticity.

For an introductory rigid robot model, we often neglect some of these secondary effects.

---

## 121–126 min — Practical Example: Gravity Compensation

Consider a robot moving slowly.

If:

$$
\dot q\approx0
$$

and:

$$
\ddot q\approx0
$$

then:

$$
M(q)\ddot q\approx0
$$

and:

$$
C(q,\dot q)\dot q\approx0
$$

Therefore:

$$
\boxed{
\tau\approx g(q)
}
$$

This is gravity compensation.

A controller can calculate $g(q)$ and apply it continuously.

Then the operator may be able to move the robot arm easily by hand because the motors compensate for the weight.

This principle is widely used in:

- collaborative robots;
- hand-guiding;
- teaching modes;
- exoskeletons.

---

## 126–131 min — Practical Example: Computed Torque

Suppose we know the desired acceleration:

$$
\ddot q_d
$$

Then a feedforward torque can be generated as:

$$
\tau_{ff}
=
M(q)\ddot q_d
+
C(q,\dot q)\dot q
+
g(q)
$$

This torque approximately produces the desired motion if the model is accurate.

Then we add feedback:

$$
\tau
=
\tau_{ff}
+
K_p(q_d-q)
+
K_d(\dot q_d-\dot q)
$$

This is the basis of inverse-dynamics or computed-torque control.

You can now see why robot dynamics is essential for Chapter 5.

---

## 131–136 min — Common Student Mistakes

Let us discuss several frequent mistakes.

### Mistake 1: forgetting rotational kinetic energy

A rigid link has both translational and rotational kinetic energy.

### Mistake 2: using the joint position instead of center-of-mass position

Potential and translational kinetic energy must use the center of mass.

### Mistake 3: using the wrong sign for potential energy

The sign depends on the chosen vertical coordinate.

### Mistake 4: forgetting coupling terms

For multi-link robots, kinetic energy usually contains terms like:

$$
\dot q_1\dot q_2
$$

### Mistake 5: assuming the inertia matrix is constant

Usually:

$$
M=M(q)
$$

because effective inertia changes with posture.

### Mistake 6: confusing $C$ with $C\dot q$

The physically relevant torque contribution is:

$$
C(q,\dot q)\dot q
$$

### Mistake 7: mixing degrees and radians

Differentiation assumes angular quantities in radians.

---

## 136–140 min — Summary and Review Questions

Let us summarize.

The Lagrangian is:

$$
\boxed{
L=K-P
}
$$

For each generalized coordinate:

$$
\boxed{
\frac{d}{dt}
\left(
\frac{\partial L}{\partial\dot q_i}
\right)
-
\frac{\partial L}{\partial q_i}
=
\tau_i
}
$$

The total kinetic energy can be written as:

$$
\boxed{
K
=
\frac{1}{2}
\dot q^T
M(q)
\dot q
}
$$

The gravitational generalized force is obtained from potential energy:

$$
\boxed{
g(q)
=
\frac{\partial P}{\partial q}
}
$$

The final robot equation is:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
}
$$

with additional friction and external-force terms when needed.

Important properties include:

$$
M(q)=M^T(q)
$$

and $M(q)$ is positive definite.

The Lagrangian method is especially valuable because it exposes the structure required for robot control.

Please review these questions:

1. What is a generalized coordinate?
2. Why are robot joint variables natural generalized coordinates?
3. What are the two components of rigid-body kinetic energy?
4. How is gravitational potential energy calculated?
5. What is the Lagrangian?
6. State the Euler–Lagrange equation.
7. How does the inertia matrix arise from kinetic energy?
8. Why is the inertia matrix configuration-dependent?
9. Why is $M(q)$ symmetric?
10. What do off-diagonal terms of $M(q)$ represent?
11. How are gravity torques obtained from potential energy?
12. Where do Coriolis and centrifugal terms come from?
13. What is the role of Christoffel symbols?
14. Why is the property of $\dot M-2C$ useful?
15. How are friction terms included?
16. How do Newton–Euler and Lagrangian dynamics differ conceptually?
17. Why is the Lagrangian formulation useful in robot control?
18. How does gravity compensation follow from the dynamic model?
19. How is computed-torque control related to the robot dynamic equation?

In the next section, **3-8. Robot Singularities**, we will study singularities in much more depth: geometric singularities, Jacobian rank loss, boundary and internal singularities, wrist singularities, velocity amplification, force behavior, manipulability, and practical singularity avoidance.

## Prompt:
9/26/2026, 2:56:30 AM

next question, in more detail.

## Response:
9/26/2026, 2:56:31 AM

# Section 3-8. Robot Singularities

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

Today we complete Chapter 3 with a very important topic:

**Robot Singularities.**

We have already encountered singularities several times.

In inverse kinematics, we saw that some configurations cause solution difficulties.

In velocity kinematics, we saw that the Jacobian may lose rank.

In dynamics and control, singular configurations can create very large joint velocities or poor force-transmission characteristics.

Today, we will bring all of these ideas together.

The key equation is:

$$
\boxed{
\dot{x}=J(q)\dot{q}
}
$$

A singularity occurs when the Jacobian loses rank.

For a square Jacobian, one common condition is:

$$
\boxed{
\det J(q)=0
}
$$

At a singular configuration, the robot loses one or more instantaneous motion capabilities in task space.

By the end of this lecture, you should understand:

1. what a singularity is;
2. how singularities arise from mechanism geometry;
3. Jacobian rank loss;
4. boundary and internal singularities;
5. examples for planar and 6-axis robots;
6. wrist singularities;
7. velocity amplification;
8. force and torque behavior near singularities;
9. manipulability;
10. practical singularity detection and avoidance.

---

## 5–10 min — What Is a Singularity?

Let us begin with the physical meaning.

Suppose a robot can normally move its end effector in several independent directions.

At a certain configuration, two of those directions may become dependent.

Then the robot loses instantaneous freedom in task space.

That configuration is singular.

Mathematically:

$$
\dot{x}=J(q)\dot q
$$

If $J$ has full rank, the robot can generate the expected number of independent task-space velocities.

If:

$$
\operatorname{rank}(J)
$$

decreases, the mapping becomes degenerate.

Therefore:

$$
\boxed{
\text{Singularity}
\Longleftrightarrow
\text{Loss of Jacobian rank}
}
$$

This is the most important definition.

---

## 10–16 min — Why Singularities Matter

Singularities are not just theoretical.

They create practical problems.

Near a singularity:

- joint velocities may become extremely large;
- small Cartesian commands may require large joint motion;
- control becomes numerically sensitive;
- path tracking may degrade;
- the robot may lose the ability to move in some direction;
- certain Cartesian forces may require very large or poorly conditioned joint torques.

So singularities directly affect:

- planning;
- control;
- safety;
- mechanism design;
- robot programming.

---

## 16–24 min — Example: 2R Planar Robot

Let us return to the two-link planar robot.

The Jacobian is:

$$
J=
\begin{bmatrix}
-L_1\sin\theta_1-L_2\sin(\theta_1+\theta_2)
&
-L_2\sin(\theta_1+\theta_2)
\\
L_1\cos\theta_1+L_2\cos(\theta_1+\theta_2)
&
L_2\cos(\theta_1+\theta_2)
\end{bmatrix}
$$

Its determinant is:

$$
\det J
=
L_1L_2\sin\theta_2
$$

Therefore the singularity condition is:

$$
\sin\theta_2=0
$$

which gives:

$$
\boxed{
\theta_2=0
}
$$

or

$$
\boxed{
\theta_2=\pi
}
$$

Physically, the two links become collinear.

The arm is either fully stretched or folded back.

At those configurations, the robot loses one independent Cartesian velocity direction.

---

## 24–30 min — Geometric Meaning of the 2R Singularity

Let us understand this physically.

Suppose the arm is fully stretched.

Both joint rotations produce end-effector motion in nearly the same tangential direction.

The two Jacobian columns become linearly dependent.

Therefore:

$$
J_1 \parallel J_2
$$

and the rank decreases.

This means the robot cannot instantaneously move in an arbitrary planar direction.

The singularity is therefore not caused by software.

It comes directly from mechanism geometry.

This is an important point:

$$
\boxed{
\text{Singularity is fundamentally a geometric property of the mechanism.}
}
$$

---

## 30–36 min — Boundary Singularities

One common type is the **boundary singularity**.

These usually occur at the edge of the robot workspace.

For the 2R robot, when:

$$
\theta_2=0
$$

the arm is fully extended.

The end effector lies on the outer workspace boundary:

$$
r=L_1+L_2
$$

When:

$$
\theta_2=\pi
$$

the arm is folded.

This may correspond to the inner boundary:

$$
r=|L_1-L_2|
$$

So boundary singularities are often associated with maximum or minimum reach.

---

## 36–41 min — Internal Singularities

Not all singularities occur at workspace boundaries.

Some occur inside the workspace.

These are called **internal singularities**.

For more complex robots, the arm may be well inside the reachable volume but still lose one degree of instantaneous motion.

Typical causes include:

- axis alignment;
- wrist-axis coincidence;
- special joint combinations.

Internal singularities are often more dangerous operationally because the robot can encounter them during normal motion through the middle of the workspace.

---

## 41–47 min — Singularity of a 6-Axis Industrial Robot

A typical six-axis articulated robot can have several singularity families.

Common categories are:

- shoulder singularity;
- elbow singularity;
- wrist singularity.

### Shoulder singularity

This occurs when the wrist center lies on or near the axis of the first joint.

Then rotation of the base may not create an independent Cartesian effect in the expected way.

### Elbow singularity

This occurs when arm links become aligned in a critical geometry.

It is analogous to the 2R planar stretched-arm condition.

### Wrist singularity

This occurs when two wrist axes become aligned.

This is very common in spherical wrists.

---

## 47–53 min — Wrist Singularity

Consider a spherical wrist with three rotational joints.

Suppose the wrist orientation is represented as:

$$
R=
R_z(\theta_4)
R_y(\theta_5)
R_z(\theta_6)
$$

When:

$$
\theta_5=0
$$

the first and third wrist axes align.

Then $\theta_4$ and $\theta_6$ are no longer independently observable from the end-effector orientation.

Only their combination may matter.

This is analogous to gimbal lock.

So:

$$
\boxed{
\theta_5=0
}
$$

is a typical wrist singularity condition for this type of wrist.

At that configuration, one rotational degree of freedom is lost instantaneously.

---

## 53–58 min — Rank Interpretation

Suppose a 6-DOF robot has a $6\times6$ Jacobian.

Normally:

$$
\operatorname{rank}(J)=6
$$

At a singularity:

$$
\operatorname{rank}(J)<6
$$

Suppose rank becomes 5.

Then one independent task-space velocity direction is lost.

If rank becomes 4, two directions are lost.

Therefore, rank tells us how many independent instantaneous motions the robot can generate.

This interpretation is more general than the determinant.

The determinant only works directly for square Jacobians.

Rank applies to any Jacobian shape.

---

## 58–64 min — Inverse Velocity Near a Singularity

Normally, for a square nonsingular Jacobian:

$$
\dot q=J^{-1}\dot x
$$

Near singularity, $J^{-1}$ becomes ill-conditioned.

This means small changes in $\dot x$ can cause very large changes in $\dot q$.

For example, suppose the desired Cartesian velocity is modest:

$$
\|\dot x\|=0.01
$$

but because the Jacobian is near singular, the required joint velocity may become:

$$
\|\dot q\|=10
$$

or even larger.

This is velocity amplification.

Physically, the robot has poor mechanical leverage in that direction.

---

## 64–69 min — Condition Number

A useful way to quantify proximity to singularity is the condition number.

For Jacobian singular values:

$$
\sigma_1\ge\sigma_2\ge\cdots\ge\sigma_r
$$

the condition number is:

$$
\boxed{
\kappa(J)=\frac{\sigma_{\max}}{\sigma_{\min}}
}
$$

If:

$$
\sigma_{\min}\rightarrow0
$$

then:

$$
\kappa(J)\rightarrow\infty
$$

A large condition number means the robot is poorly conditioned.

That means:

- motion mapping is sensitive;
- inverse velocity is unstable;
- small Cartesian errors can produce large joint corrections.

So in practice, singularity monitoring often uses singular values or condition number rather than only checking:

$$
\det J=0
$$

---

## 69–74 min — Singular Value Decomposition

The singular value decomposition is:

$$
\boxed{
J=U\Sigma V^T
}
$$

where:

- $U$: task-space direction matrix;
- $V$: joint-space direction matrix;
- $\Sigma$: diagonal matrix of singular values.

The singular values tell us how strongly joint velocity is mapped into task-space velocity along certain directions.

If one singular value is very small, then the robot has very poor velocity capability in the corresponding task-space direction.

At an exact singularity:

$$
\sigma_i=0
$$

for at least one $i$.

SVD is therefore a powerful tool for singularity analysis.

---

## 74–80 min — Manipulability Measure

A well-known manipulability measure is:

$$
\boxed{
w(q)=\sqrt{\det(JJ^T)}
}
$$

For a square Jacobian:

$$
w=|\det J|
$$

At a singularity:

$$
\boxed{
w=0
}
$$

Away from singularity, larger $w$ often indicates better overall motion capability.

For the 2R planar robot:

$$
\det J=L_1L_2\sin\theta_2
$$

so:

$$
w
=
|L_1L_2\sin\theta_2|
$$

Maximum manipulability occurs roughly when:

$$
|\sin\theta_2|=1
$$

so:

$$
\theta_2=\pm90^\circ
$$

This corresponds to a bent elbow rather than a stretched arm.

---

## 80–85 min — Velocity Ellipsoid

The Jacobian can also be visualized using the velocity ellipsoid.

Suppose joint speeds satisfy:

$$
\dot q^T\dot q=1
$$

Then:

$$
\dot x=J\dot q
$$

defines an ellipsoid in task-space velocity.

The long axis indicates a direction in which the robot can generate relatively large Cartesian velocity.

The short axis indicates a direction with poor velocity capability.

Near a singularity, one axis shrinks toward zero.

At exact singularity, the ellipsoid collapses in one dimension.

This gives a very intuitive geometric picture of rank loss.

---

## 85–90 min — Force Behavior Near Singularities

Now let us consider force.

From statics:

$$
\boxed{
\tau=J^TF
}
$$

or, when invertible:

$$
F=J^{-T}\tau
$$

Near a singularity, the force relationship becomes highly directional.

In some directions, a robot may generate large Cartesian force with relatively small joint torque.

In other directions, force controllability may become poor.

So singularities create dual effects:

- poor velocity capability in certain directions;
- unusual force amplification characteristics.

This velocity-force duality is very important.

---

## 90–95 min — Singularity and Mechanical Advantage

Think of a straightened human arm.

If your arm is nearly straight and someone pushes directly along the arm axis, the geometry transmits force differently than if the elbow is bent.

Robot mechanisms behave similarly.

Near a singularity, the mechanical advantage can become very large in one direction.

This is why:

$$
\boxed{
\text{Velocity transmission and force transmission are strongly configuration-dependent.}
}
$$

This is also why robot posture matters even when the end-effector position is the same.

---

## 95–100 min — Singularities and Inverse Kinematics

Singularities also affect inverse kinematics.

Suppose two IK branches meet at a singular configuration.

At the singularity, the distinction between those branches may disappear.

For example, elbow-up and elbow-down solutions can merge when the arm is fully stretched.

Similarly, wrist-flip and non-flip configurations can merge at a wrist singularity.

So singularities often occur where the structure of inverse-kinematic solutions changes.

That is another reason singularities are fundamental.

---

## 100–105 min — Practical Problems in Robot Motion

Suppose a robot follows a Cartesian line.

The path itself may appear simple.

But if the line passes close to a singularity, the required joint velocities can change dramatically.

A controller may then encounter:

- joint-speed saturation;
- tracking error;
- abrupt posture changes;
- numerical instability.

So path planning cannot only ask:

**Is the path collision-free?**

It must also ask:

**Is the path kinematically well-conditioned?**

---

## 105–110 min — Singularity Avoidance

There are several practical strategies.

### 1. Path modification

Move the Cartesian path slightly away from the singular region.

### 2. Configuration selection

Choose another inverse-kinematic branch.

### 3. Redundancy

Use extra degrees of freedom to avoid poor postures.

### 4. Velocity limitation

Reduce commanded Cartesian speed near singularities.

### 5. Damped least squares

Use:

$$
J^\#
=
J^T(JJ^T+\lambda^2I)^{-1}
$$

instead of a direct inverse.

This prevents extreme joint velocities.

---

## 110–115 min — Damped Least-Squares Interpretation

The damped least-squares solution can be viewed as minimizing:

$$
\boxed{
\|J\dot q-\dot x_d\|^2
+
\lambda^2\|\dot q\|^2
}
$$

The first term tries to follow the desired Cartesian velocity.

The second penalizes excessive joint velocity.

So near a singularity, the algorithm accepts some Cartesian error in exchange for bounded joint motion.

This is a very practical trade-off.

When:

$$
\lambda=0
$$

we recover the pseudoinverse solution.

When $\lambda$ increases, the motion becomes more conservative.

---

## 115–120 min — Singularities in Redundant Robots

A redundant robot may have:

$$
n>m
$$

For example:

$$
n=7,\qquad m=6
$$

Even though the robot has extra joints, it can still become singular.

Redundancy does not eliminate singularities automatically.

However, redundancy gives us more freedom to avoid them.

Using null-space motion:

$$
\dot q
=
J^\dagger\dot x
+
(I-J^\dagger J)z
$$

we can choose $z$ to move the robot away from singularity while preserving the main end-effector motion.

For example, we may maximize manipulability:

$$
z
=
k\nabla w(q)
$$

so the robot tends to move toward configurations with larger $w$.

---

## 120–125 min — Singularity Detection in Software

A practical robot controller may monitor one or more indicators.

Possible indicators include:

$$
|\det J|
$$

for square Jacobians,

$$
\sigma_{\min}
$$

the smallest singular value,

$$
\kappa(J)
$$

the condition number,

or:

$$
w(q)
$$

the manipulability measure.

For example, software may define a threshold:

$$
\sigma_{\min}<\varepsilon
$$

and then declare the robot close to singularity.

The controller can respond by:

- reducing speed;
- changing posture;
- modifying the path;
- activating damping.

---

## 125–130 min — Example: 2R Robot Near Singularity

Let us consider:

$$
L_1=L_2=1
$$

and:

$$
\theta_2=5^\circ
$$

Then:

$$
\det J
=
L_1L_2\sin\theta_2
$$

so:

$$
\det J
=
\sin5^\circ
\approx0.0872
$$

This is small.

At:

$$
\theta_2=1^\circ
$$

we get:

$$
\det J
\approx0.01745
$$

At:

$$
\theta_2=0^\circ
$$

we get:

$$
\det J=0
$$

This demonstrates that the robot becomes progressively more ill-conditioned as the arm approaches full extension.

The practical problem begins before the exact singularity.

So we should not think only in terms of:

$$
\det J=0
$$

but also in terms of **distance from singularity**.

---

## 130–135 min — Common Student Mistakes

Let us discuss common mistakes.

### Mistake 1: thinking singularity means the robot is broken

A singularity is a geometric configuration, not a hardware failure.

### Mistake 2: checking only determinant

Determinant is useful only for square Jacobians and does not measure proximity very robustly.

### Mistake 3: assuming singularity occurs only at workspace boundaries

Internal and wrist singularities also exist.

### Mistake 4: thinking the robot cannot move at all

At a singularity, the robot usually loses only certain instantaneous task-space directions.

### Mistake 5: ignoring orientation singularities

Even when position is well behaved, wrist orientation can become singular.

### Mistake 6: treating exact singularity and near-singularity as the same practical problem

In practice, near-singular motion can already be problematic.

---

## 135–140 min — Relationship to Mechanism Design

Singularity analysis should influence robot design.

Designers may adjust:

- link lengths;
- joint-axis arrangement;
- wrist geometry;
- joint ranges.

The goal is not always to eliminate singularities completely, because that may be impossible.

Instead, designers try to:

- move singularities away from typical task regions;
- enlarge well-conditioned workspace;
- improve manipulability.

So singularity analysis belongs not only to control.

It also belongs to mechanism design.

---

## 140–145 min — Relationship to Planning and Control

Singularities connect Chapter 3 to the next chapters.

In planning, we may penalize configurations close to singularity.

For example, a planning cost may include:

$$
J_{\text{plan}}
=
J_{\text{distance}}
+
\alpha\frac{1}{w(q)+\varepsilon}
$$

This encourages the planner to avoid low-manipulability regions.

In control, singularity-robust inverse methods are used.

So singularity analysis is a bridge between:

$$
\boxed{
\text{Kinematics}
\rightarrow
\text{Planning}
\rightarrow
\text{Control}
}
$$

---

## 145–150 min — Summary and Review Questions

Let us summarize.

The basic velocity relation is:

$$
\boxed{
\dot x=J(q)\dot q
}
$$

A singularity occurs when:

$$
\boxed{
\operatorname{rank}(J)
\text{ decreases}
}
$$

For a square Jacobian:

$$
\boxed{
\det J=0
}
$$

For the 2R planar robot:

$$
\boxed{
\det J=L_1L_2\sin\theta_2
}
$$

so singularities occur at:

$$
\boxed{
\theta_2=0,\pi
}
$$

Important singularity types include:

- boundary singularities;
- internal singularities;
- shoulder singularities;
- elbow singularities;
- wrist singularities.

Near singularities:

- joint velocities may become very large;
- inverse kinematics becomes sensitive;
- force-transmission properties change;
- controller performance degrades.

Useful indicators include:

$$
\sigma_{\min}
$$

$$
\kappa(J)
$$

and:

$$
w(q)=\sqrt{\det(JJ^T)}
$$

A common singularity-robust inverse is:

$$
\boxed{
J^\#
=
J^T(JJ^T+\lambda^2I)^{-1}
}
$$

Please review these questions:

1. What is the formal definition of a robot singularity?
2. Why does Jacobian rank matter?
3. What is the difference between a boundary and an internal singularity?
4. Why is a fully stretched 2R robot singular?
5. What is a wrist singularity?
6. How is wrist singularity related to axis alignment?
7. Why do joint velocities become large near singularity?
8. What is the Jacobian condition number?
9. What does the smallest singular value tell us?
10. What is manipulability?
11. What is the velocity ellipsoid?
12. How are force-transmission properties affected near singularity?
13. Why can inverse-kinematic branches merge at a singularity?
14. What practical methods are used to avoid singularity problems?
15. How can redundancy help avoid singularities?
16. Why should singularity analysis be considered during mechanism design?
17. Why should planners consider singularities even when a path is collision-free?

With this section, we complete **Chapter 3: Robot Kinematics and Dynamics**.

The next section is **4-1. Overview of Robot Planning**, where we move from describing robot motion to deciding what motion the robot should execute.

## Prompt:
9/26/2026, 3:00:52 AM

next question, in more detail.

## Response:
9/26/2026, 3:00:53 AM

# Section 4-1. Overview of Robot Planning

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

We have now completed Chapter 3, where we studied how robot motion is represented and analyzed.

We learned:

$$
x=f(q)
$$

for forward kinematics,

$$
q=f^{-1}(x)
$$

for inverse kinematics,

$$
\dot x=J(q)\dot q
$$

for velocity kinematics, and

$$
\tau=M(q)\ddot q+C(q,\dot q)\dot q+g(q)
$$

for robot dynamics.

Today we begin Chapter 4:

**Robot Planning.**

Up to now, we mainly answered:

**How does a robot move?**

Now we ask:

**How should the robot move in order to accomplish a task?**

This is the central question of robot planning.

Robot planning sits between perception and control.

A useful system view is:

$$
\boxed{
\text{Perception}
\rightarrow
\text{Planning}
\rightarrow
\text{Control}
\rightarrow
\text{Robot Motion}
}
$$

Planning converts a task goal into a feasible motion.

For example, suppose a robot must pick up a component from a table and place it inside a machine.

The robot must determine:

- where the object is;
- where to approach it;
- how to avoid obstacles;
- how to orient the gripper;
- how fast to move;
- how to satisfy joint limits;
- how to avoid singularities.

This is planning.

By the end of today's lecture, you should understand:

1. what robot planning means;
2. the different levels of planning;
3. the difference between path and trajectory;
4. configuration space;
5. obstacles in configuration space;
6. planning constraints;
7. global and local planning;
8. deterministic and sampling-based planning;
9. planning cost functions;
10. the relationship among task planning, motion planning, and control.

---

## 5–12 min — What Is Robot Planning?

Let us begin with a definition.

Robot planning is the process of determining a sequence of states or actions that moves the robot from an initial condition to a desired goal while satisfying physical and task constraints.

A very general expression is:

$$
\boxed{
\text{Plan}
=
\text{Initial State}
\rightarrow
\text{Goal State}
}
$$

subject to constraints.

For motion planning:

$$
q(0)=q_{\text{start}}
$$

and:

$$
q(T)=q_{\text{goal}}
$$

while:

$$
q(t)\in \mathcal{C}_{\text{free}}
$$

for all $t$.

Here:

$$
\mathcal{C}_{\text{free}}
$$

means the set of collision-free robot configurations.

This already tells us that planning is not only about finding a geometric connection.

It must find a feasible one.

---

## 12–18 min — Different Levels of Robot Planning

Robot planning exists at several levels.

A useful hierarchy is:

$$
\boxed{
\text{Mission Planning}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Task Planning}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Motion Planning}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Trajectory Planning}
}
$$

Let us distinguish them.

### Mission planning

Mission planning answers:

**What major objective should the robot accomplish?**

For a warehouse robot:

- deliver package A to station B;
- then recharge;
- then collect another package.

### Task planning

Task planning decomposes the mission into symbolic actions.

For example:

1. approach shelf;
2. detect object;
3. grasp object;
4. lift object;
5. move to destination;
6. place object.

### Motion planning

Motion planning answers:

**How should the robot move geometrically from one configuration to another?**

### Trajectory planning

Trajectory planning adds time.

It specifies:

$$
q(t)
$$

and usually:

$$
\dot q(t),\qquad
\ddot q(t)
$$

So planning exists from very abstract decisions down to detailed robot motion.

---

## 18–24 min — Path vs Trajectory

Students often confuse these two terms.

A **path** describes geometry.

A **trajectory** describes geometry plus time.

A path may be represented as:

$$
\boxed{
q=q(s)
}
$$

where $s$ is a path parameter.

The path tells us which configurations the robot passes through.

It does not necessarily say when the robot reaches each one.

A trajectory is:

$$
\boxed{
q=q(t)
}
$$

and therefore defines:

$$
\dot q(t)
$$

and:

$$
\ddot q(t)
$$

So:

$$
\boxed{
\text{Path}
=
\text{Where to move}
}
$$

while:

$$
\boxed{
\text{Trajectory}
=
\text{Where and when to move}
}
$$

This distinction is fundamental for Chapters 4-2 and 4-3.

---

## 24–31 min — Why Planning Is Necessary

Why can we not simply move directly from start to goal?

Consider a robot arm in a factory.

The start position is on one side of a fixture.

The goal is on the other side.

A straight-line motion in Cartesian space may pass directly through the fixture.

Or a joint-space interpolation may cause another part of the robot arm to collide with the machine.

Therefore, planning must consider the **entire robot geometry**, not only the end effector.

A valid plan must satisfy several constraints:

- collision avoidance;
- joint limits;
- velocity limits;
- acceleration limits;
- torque limits;
- singularity avoidance;
- task-specific orientation requirements.

Thus:

$$
\boxed{
\text{Shortest path}
\neq
\text{Best path}
}
$$

A slightly longer path may be safer, smoother, or dynamically easier.

---

## 31–38 min — Configuration Space

One of the most important concepts in robot planning is **configuration space**, often called **C-space**.

For an $n$-joint robot, a configuration is:

$$
q=
\begin{bmatrix}
q_1\\
q_2\\
\vdots\\
q_n
\end{bmatrix}
$$

The configuration space is the set of all possible configurations.

For a 2R planar robot:

$$
q=
\begin{bmatrix}
\theta_1\\
\theta_2
\end{bmatrix}
$$

So C-space is two-dimensional.

For a 6-axis robot:

$$
q\in\mathbb{R}^6
$$

subject to joint-angle periodicity and joint limits.

The important idea is:

A complete robot posture becomes one point in C-space.

So instead of planning the motion of every link separately, we plan the movement of a point through configuration space.

This is a powerful abstraction.

---

## 38–44 min — Obstacles in Configuration Space

Suppose the physical environment contains an obstacle.

In workspace, the obstacle may be a box.

But in configuration space, the forbidden region is the set of all robot configurations that cause collision with that box.

We denote this region as:

$$
\mathcal C_{\text{obs}}
$$

The collision-free region is:

$$
\boxed{
\mathcal C_{\text{free}}
=
\mathcal C\setminus\mathcal C_{\text{obs}}
}
$$

Then the planning problem becomes:

Find a continuous path

$$
q(s)
$$

such that:

$$
q(0)=q_s
$$

$$
q(1)=q_g
$$

and:

$$
q(s)\in\mathcal C_{\text{free}}
$$

for every $s\in[0,1]$.

This is the classical motion-planning formulation.

---

## 44–49 min — Simple 2R C-Space Example

Imagine a planar 2R robot near a rectangular obstacle.

The physical robot has two links.

A collision depends on both:

$$
\theta_1
$$

and:

$$
\theta_2
$$

Therefore, in the $(\theta_1,\theta_2)$ plane, all colliding configurations form regions.

The planning problem becomes:

Move a point from:

$$
(\theta_{1s},\theta_{2s})
$$

to:

$$
(\theta_{1g},\theta_{2g})
$$

without entering the forbidden region.

This converts a complicated moving-arm problem into a point-motion problem.

However, for a 6-axis robot, configuration space becomes six-dimensional.

That is why general robot planning is computationally difficult.

---

## 49–55 min — The Curse of Dimensionality

Suppose we discretize each joint into 100 possible values.

For a 2-joint robot, the number of grid configurations is:

$$
100^2=10^4
$$

For a 6-joint robot:

$$
100^6=10^{12}
$$

This is one trillion configurations.

So exhaustive search quickly becomes impossible.

This problem is often referred to as the **curse of dimensionality**.

It explains why motion planning for high-DOF robots requires intelligent search algorithms instead of brute force.

This also explains the popularity of sampling-based methods such as:

- PRM;
- RRT.

We will study these in Section 4-2.

---

## 55–61 min — State Space vs Configuration Space

Configuration space includes only generalized position variables.

But for dynamic planning, position alone may not be enough.

We may need velocity too.

Then we define a state:

$$
x_s=
\begin{bmatrix}
q\\
\dot q
\end{bmatrix}
$$

The set of all states is called **state space**.

So:

$$
\boxed{
\text{Configuration Space}
\rightarrow
q
}
$$

while:

$$
\boxed{
\text{State Space}
\rightarrow
(q,\dot q)
}
$$

For simple geometric path planning, configuration space is sufficient.

For dynamically constrained planning, state space may be necessary.

---

## 61–66 min — Planning Constraints

Let us classify planning constraints.

### Geometric constraints

Examples:

- avoid obstacles;
- remain inside workspace;
- maintain tool orientation.

### Kinematic constraints

Examples:

$$
q_{\min}\le q\le q_{\max}
$$

$$
|\dot q_i|\le \dot q_{i,\max}
$$

### Dynamic constraints

Examples:

$$
|\ddot q_i|\le\ddot q_{i,\max}
$$

$$
|\tau_i|\le\tau_{i,\max}
$$

### Task constraints

Examples:

- keep a cup upright;
- maintain welding angle;
- keep camera pointed at an object;
- maintain contact force.

So a practical planner is solving a constrained optimization problem.

---

## 66–71 min — Global and Local Planning

Planning algorithms can broadly be divided into global and local methods.

### Global planning

A global planner uses a larger model of the environment and tries to determine a complete route from start to goal.

Advantages:

- can avoid large obstacle regions;
- may find globally good paths.

Disadvantages:

- higher computation;
- depends on map quality.

### Local planning

A local planner reacts to nearby obstacles or short-term information.

Advantages:

- fast;
- reactive;
- useful in dynamic environments.

Disadvantages:

- may become trapped;
- may not know how to reach a distant goal efficiently.

Many practical systems combine both.

So:

$$
\boxed{
\text{Global Planner}
+
\text{Local Planner}
}
$$

is a common architecture.

---

## 71–76 min — Deliberative and Reactive Planning

This leads to another distinction.

### Deliberative planning

The robot predicts consequences before acting.

It builds a plan.

Example:

$$
\text{Map}
\rightarrow
\text{Search}
\rightarrow
\text{Path}
$$

### Reactive planning

The robot reacts directly to sensor information.

For example:

$$
\text{Obstacle Close}
\rightarrow
\text{Turn Away}
$$

Reactive systems respond quickly but may make poor long-term decisions.

Modern robots often use a hybrid architecture:

$$
\boxed{
\text{Deliberative Global Planning}
+
\text{Reactive Local Response}
}
$$

---

## 76–82 min — Planning as Search

Many planning problems can be understood as search.

Suppose the environment is represented as a graph:

$$
G=(V,E)
$$

where:

- $V$: possible states or configurations;
- $E$: allowed transitions.

Then the planner searches for:

$$
v_s\rightarrow v_g
$$

A path may be represented as:

$$
P=
(v_0,v_1,\ldots,v_k)
$$

A cost can be assigned:

$$
J(P)=\sum_{i=0}^{k-1}c(v_i,v_{i+1})
$$

Then the planner tries to find:

$$
\boxed{
P^*=\arg\min_P J(P)
}
$$

subject to feasibility.

This connects robot planning to graph algorithms and optimization.

---

## 82–87 min — What Does “Optimal” Mean?

Optimal does not always mean shortest.

We may minimize distance:

$$
J=
\int ds
$$

or time:

$$
J=T
$$

or energy:

$$
J=
\int_0^T
\tau^T\dot q\,dt
$$

or joint motion:

$$
J=
\int_0^T
\|\dot q\|^2dt
$$

We may also penalize:

- obstacle proximity;
- singularity proximity;
- high torque;
- high acceleration.

A general cost could be:

$$
\boxed{
J
=
w_1J_{\text{length}}
+
w_2J_{\text{energy}}
+
w_3J_{\text{safety}}
+
w_4J_{\text{smoothness}}
}
$$

So planning is often a multi-objective problem.

---

## 87–92 min — Planning in Joint Space vs Cartesian Space

A robot may plan in:

- joint space;
- Cartesian space.

### Joint-space planning

We define:

$$
q(s)
$$

Advantages:

- joint limits are easy to check;
- robot controller works directly in joint coordinates.

Disadvantages:

- end-effector path may be unintuitive.

### Cartesian-space planning

We define:

$$
x(s)
$$

Advantages:

- intuitive tool motion;
- useful for welding, painting, machining.

Disadvantages:

- inverse kinematics is required;
- singularities may occur;
- multiple IK branches may exist.

So the choice depends on the task.

---

## 92–97 min — Example: Joint-Space Straight Line

Suppose:

$$
q_s=
\begin{bmatrix}
0^\circ\\
20^\circ
\end{bmatrix}
$$

and:

$$
q_g=
\begin{bmatrix}
90^\circ\\
60^\circ
\end{bmatrix}
$$

A simple joint-space path is:

$$
\boxed{
q(s)
=
q_s+s(q_g-q_s)
}
$$

with:

$$
0\le s\le1
$$

So:

$$
q_1(s)=90^\circ s
$$

and:

$$
q_2(s)=20^\circ+40^\circ s
$$

This is a straight line in joint space.

But the end effector generally does not move in a straight line in Cartesian space.

This distinction is important.

---

## 97–102 min — Example: Cartesian Straight Line

Suppose we want the tool position to move from:

$$
p_s
$$

to:

$$
p_g
$$

along a Cartesian straight line.

Then:

$$
\boxed{
p(s)
=
p_s+s(p_g-p_s)
}
$$

This guarantees a straight line for the tool point.

However, for every $s$, we must solve:

$$
q(s)=f^{-1}(p(s))
$$

This may create problems if:

- the path leaves the workspace;
- IK branch changes;
- a singularity is encountered;
- joint limits are violated.

So even a geometrically simple Cartesian path can be difficult in joint space.

---

## 102–107 min — Collision Checking

A planner must determine whether a robot configuration is safe.

We define a collision-checking function:

$$
\text{collision}(q)
=
\begin{cases}
1,& \text{collision}\\
0,& \text{free}
\end{cases}
$$

Collision checking may include:

- robot vs environment;
- robot self-collision;
- tool vs fixture;
- payload vs environment.

In many practical planning systems, collision checking consumes a large fraction of computation time.

This is because each candidate configuration may require geometric tests between many robot links and environment objects.

---

## 107–112 min — Safety Margin

Avoiding exact collision is not always enough.

Suppose the planned path passes only one millimeter from an obstacle.

Mathematically, it may be collision-free.

Practically, calibration error or structural deflection may cause impact.

Therefore, planners often use a safety margin.

If the minimum distance is:

$$
d(q)
$$

we may require:

$$
\boxed{
d(q)\ge d_{\min}
}
$$

We can also include an obstacle cost:

$$
J_{\text{obs}}
=
\frac{1}{d(q)+\varepsilon}
$$

so configurations close to obstacles are penalized.

---

## 112–117 min — Planning Around Singularities

We studied singularities in the previous section.

A planner should not only avoid collision.

It should also avoid badly conditioned configurations when possible.

Suppose manipulability is:

$$
w(q)
=
\sqrt{\det(JJ^T)}
$$

We can define a constraint:

$$
w(q)\ge w_{\min}
$$

or a cost:

$$
J_{\text{sing}}
=
\frac{1}{w(q)+\varepsilon}
$$

Then the planner tends to prefer configurations farther from singularity.

This illustrates how kinematics and planning are connected.

---

## 117–122 min — Static vs Dynamic Environments

Planning difficulty also depends on the environment.

### Static environment

Obstacles do not move.

Examples:

- factory fixtures;
- walls;
- machine tools.

A path can often be planned once.

### Dynamic environment

Obstacles may move.

Examples:

- people;
- vehicles;
- other robots.

Now the planner must reason about time.

An obstacle position becomes:

$$
p_o(t)
$$

So a path that is safe geometrically may be unsafe at a particular time.

This often requires repeated replanning.

---

## 122–127 min — Offline and Online Planning

Another distinction is:

### Offline planning

Planning is done before the robot starts the task.

Suitable when:

- environment is known;
- task is repetitive;
- obstacles are static.

### Online planning

Planning is performed or updated during execution.

Suitable when:

- environment changes;
- perception is uncertain;
- humans are nearby.

Modern autonomous robots increasingly require online planning.

---

## 127–132 min — Complete Planning Pipeline

Let us put the process together.

Suppose a vision-guided robot must grasp an object.

First:

$$
\boxed{\text{Sense}}
$$

The camera acquires data.

Second:

$$
\boxed{\text{Perceive}}
$$

The object's pose is estimated.

Third:

$$
\boxed{\text{Define Goal}}
$$

A desired grasp pose is generated.

Fourth:

$$
\boxed{\text{Inverse Kinematics}}
$$

Candidate goal configurations are found.

Fifth:

$$
\boxed{\text{Path Planning}}
$$

A collision-free path is found.

Sixth:

$$
\boxed{\text{Trajectory Planning}}
$$

Time is assigned.

Seventh:

$$
\boxed{\text{Control}}
$$

The robot executes the trajectory.

So the full chain is:

$$
\boxed{
\text{Perception}
\rightarrow
\text{Goal}
\rightarrow
\text{IK}
\rightarrow
\text{Path}
\rightarrow
\text{Trajectory}
\rightarrow
\text{Control}
}
$$

---

## 132–137 min — Planning Failures

Planning can fail for several reasons.

### Goal unreachable

No inverse-kinematic solution exists.

### Collision blocks all routes

Start and goal lie in disconnected free-space regions.

### Joint limits

The only geometric path requires invalid joint angles.

### Singularity

A required path passes through an unacceptable singular configuration.

### Dynamic infeasibility

The path requires excessive:

$$
\dot q,\quad
\ddot q,\quad
\tau
$$

### Time limitation

The planner may not find a solution within the available computation time.

Therefore, "planning failure" does not necessarily mean the algorithm is wrong.

The task itself may be infeasible.

---

## 137–142 min — Completeness

Planning algorithms are often classified by completeness.

A **complete** planner will find a solution if one exists and report failure if none exists, given enough computation.

But exact complete planning can be expensive in high dimensions.

A **probabilistically complete** planner has the property that if a solution exists, the probability of finding it approaches one as computation increases.

Sampling-based planners such as many PRM and RRT variants have this kind of property.

This is one reason they are practical for high-dimensional robot arms.

---

## 142–147 min — Deterministic vs Sampling-Based Planning

There are two broad families.

### Deterministic methods

Examples include:

- grid search;
- visibility graphs;
- cell decomposition;
- potential-field methods in some formulations.

These explicitly or systematically explore the space.

### Sampling-based methods

Examples include:

- PRM;
- RRT;
- RRT*.

They sample configurations rather than constructing the full configuration space.

This is especially useful for high-dimensional manipulators.

We will study these methods in much more detail in Section 4-2.

---

## 147–152 min — Planning and Uncertainty

Real robots operate with uncertainty.

Sources include:

- sensor noise;
- calibration errors;
- uncertain object pose;
- actuator error;
- environment changes.

Therefore, an ideal geometric path may not be robust.

A planner may need to include uncertainty margins.

Conceptually, instead of planning exactly around an obstacle, we enlarge the forbidden region.

This is sometimes called obstacle inflation.

The principle is:

$$
\boxed{
\text{Uncertainty}
\rightarrow
\text{Larger Safety Margin}
}
$$

Robust planning becomes increasingly important in autonomous robotics.

---

## 152–157 min — Planning and Human-Robot Interaction

When humans share the workspace, planning has additional requirements.

The robot may need to consider:

- human position;
- predicted human motion;
- speed limits;
- separation distance;
- comfortable robot motion.

The best path may not be the mathematically shortest one.

For example, a robot moving a tool directly near a person's head may be technically collision-free but undesirable.

Therefore, human-aware planning may include social and safety costs.

This shows that robot planning is not purely geometric.

---

## 157–162 min — Planning vs Control

Students should understand clearly that planning and control are different.

Planning determines:

$$
q_d(t)
$$

Control tries to make:

$$
q(t)\rightarrow q_d(t)
$$

So:

$$
\boxed{
\text{Planning says what motion should occur.}
}
$$

$$
\boxed{
\text{Control makes the physical robot execute that motion.}
}
$$

A perfect planner cannot compensate for a poor controller.

A perfect controller cannot make an impossible plan feasible.

Both are necessary.

---

## 162–167 min — Planning vs Trajectory Generation

Path planning and trajectory generation are also different.

Path planning may produce:

$$
q(s)
$$

Then trajectory generation chooses:

$$
s=s(t)
$$

Therefore:

$$
q(t)=q(s(t))
$$

Different timing laws can be applied to the same geometric path.

For example, the same path can be traversed:

- slowly;
- quickly;
- with trapezoidal speed;
- with S-curve acceleration.

This decomposition is extremely useful:

$$
\boxed{
\text{Geometry}
+
\text{Timing}
=
\text{Trajectory}
}
$$

---

## 167–172 min — Example: Industrial Welding Robot

Consider a welding robot.

The task is to weld along a seam.

The tool must:

- follow the seam;
- maintain a specific orientation;
- maintain suitable speed;
- avoid fixtures;
- avoid joint limits;
- avoid singularities.

The path is constrained by the weld geometry.

Therefore, planning may focus on:

- selecting a feasible robot posture;
- deciding approach and departure motions;
- sequencing weld sections;
- optimizing joint motion.

This is quite different from warehouse navigation, but both are planning problems.

---

## 172–177 min — Example: Mobile Robot

Now consider a mobile robot in a warehouse.

The robot may have a state:

$$
x=
\begin{bmatrix}
x\\
y\\
\theta
\end{bmatrix}
$$

The planner must find a route through corridors.

But if the robot cannot move sideways, the planner must consider nonholonomic constraints.

For example, a car-like robot obeys approximately:

$$
\dot x=v\cos\theta
$$

$$
\dot y=v\sin\theta
$$

$$
\dot\theta=\frac{v}{L}\tan\delta
$$

So not every geometric curve is physically executable.

This illustrates the importance of kinematic constraints in planning.

---

## 177–182 min — Planning as Optimization

Many advanced planners can be written as optimization problems.

For example:

$$
\min_{q(t)}
J[q(t)]
$$

subject to:

$$
q(0)=q_s
$$

$$
q(T)=q_g
$$

$$
q(t)\in\mathcal C_{\text{free}}
$$

$$
|\dot q_i|\le\dot q_{i,\max}
$$

$$
|\ddot q_i|\le\ddot q_{i,\max}
$$

The cost could include:

$$
J
=
\int_0^T
\left[
\alpha\|\dot q\|^2
+
\beta\|\ddot q\|^2
+
\gamma C_{\text{obs}}(q)
\right]dt
$$

This formulation unifies planning and optimization.

---

## 182–187 min — Common Student Mistakes

Let us discuss common mistakes.

### Mistake 1: thinking planning means only path planning

Planning exists at several levels.

### Mistake 2: confusing path and trajectory

A path has no required timing.

A trajectory does.

### Mistake 3: planning only the end-effector point

The entire robot must be collision-free.

### Mistake 4: assuming a Cartesian straight line is always safe

Other robot links may collide.

### Mistake 5: ignoring joint limits

A geometric path may require impossible configurations.

### Mistake 6: ignoring singularities

A collision-free path can still be difficult or unsafe to execute.

### Mistake 7: assuming shortest is best

Safety, smoothness, energy, and dynamic feasibility may matter more.

---

## 187–192 min — Conceptual Summary of Planning

A useful way to remember robot planning is:

$$
\boxed{
\text{Goal}
+
\text{Robot Model}
+
\text{Environment Model}
+
\text{Constraints}
\rightarrow
\text{Feasible Motion}
}
$$

The planner must know:

- where we are;
- where we want to go;
- what the robot can do;
- what the environment allows.

Only then can it construct a useful motion.

---

## 192–195 min — Final Summary and Review Questions

Let us summarize the most important points.

Robot planning determines how a robot should move from an initial state to a goal while satisfying constraints.

The planning hierarchy can be written as:

$$
\boxed{
\text{Mission}
\rightarrow
\text{Task}
\rightarrow
\text{Path}
\rightarrow
\text{Trajectory}
\rightarrow
\text{Control}
}
$$

A path is:

$$
\boxed{
q=q(s)
}
$$

A trajectory is:

$$
\boxed{
q=q(t)
}
$$

Configuration space is:

$$
\boxed{
\mathcal C=\{q\}
}
$$

and collision-free space is:

$$
\boxed{
\mathcal C_{\text{free}}
=
\mathcal C\setminus\mathcal C_{\text{obs}}
}
$$

A practical planner must consider:

- collisions;
- joint limits;
- velocity limits;
- acceleration limits;
- torque limits;
- singularities;
- task constraints.

Planning may be:

- global or local;
- offline or online;
- deterministic or sampling-based;
- geometric or dynamically constrained.

The central idea is:

$$
\boxed{
\text{Planning chooses a feasible desired motion; control makes the robot execute it.}
}
$$

Please review these questions:

1. What is robot planning?
2. What is the difference between mission, task, motion, and trajectory planning?
3. What is the difference between a path and a trajectory?
4. What is configuration space?
5. What is $\mathcal C_{\text{obs}}$?
6. What is $\mathcal C_{\text{free}}$?
7. Why is high-dimensional planning difficult?
8. What is the curse of dimensionality?
9. What is the difference between configuration space and state space?
10. What are geometric, kinematic, and dynamic constraints?
11. What is the difference between global and local planning?
12. What is the difference between deliberative and reactive planning?
13. Why is shortest path not always the best path?
14. What is the difference between joint-space and Cartesian-space planning?
15. Why is collision checking computationally important?
16. Why should a planner consider singularities?
17. What is the difference between offline and online planning?
18. What does completeness mean in motion planning?
19. Why are sampling-based planners useful for high-DOF robots?
20. How are planning and control different?

In the next section, **4-2. Robot Path Planning**, we will study the actual methods used to generate collision-free paths, including configuration-space search, graph methods, A*, Dijkstra, potential fields, PRM, RRT, RRT*, path smoothing, and planning for high-dimensional manipulators.

## Prompt:
9/26/2026, 3:05:16 AM

next question, in more detail.

## Response:
9/26/2026, 3:05:21 AM

# Section 4-2. Robot Path Planning

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous section, we introduced the general idea of robot planning.

We discussed:

$$
\text{Mission Planning}
\rightarrow
\text{Task Planning}
\rightarrow
\text{Path Planning}
\rightarrow
\text{Trajectory Planning}
$$

Today, we focus specifically on:

**Robot Path Planning.**

The central problem is:

> Given a start configuration and a goal configuration, find a collision-free geometric path between them.

Mathematically, we seek:

$$
q(s),\qquad 0\le s\le1
$$

such that:

$$
q(0)=q_s
$$

$$
q(1)=q_g
$$

and:

$$
q(s)\in\mathcal C_{\text{free}}
$$

for every point along the path.

Notice that time does not yet appear.

This is the distinction between path planning and trajectory planning.

Today, we will study:

1. configuration-space formulation;
2. graph-based planning;
3. Dijkstra's algorithm;
4. A* search;
5. potential-field methods;
6. sampling-based planning;
7. probabilistic roadmaps;
8. rapidly-exploring random trees;
9. RRT*;
10. collision checking;
11. path smoothing;
12. planning for manipulators;
13. advantages and disadvantages of different algorithms.

---

# 5–10 min — Formal Statement of the Path-Planning Problem

Let us begin with a mathematical formulation.

Suppose:

$$
q_s\in\mathcal C_{\text{free}}
$$

is the start configuration and:

$$
q_g\in\mathcal C_{\text{free}}
$$

is the goal configuration.

We want to find a continuous map:

$$
\boxed{
q:[0,1]\rightarrow\mathcal C_{\text{free}}
}
$$

such that:

$$
q(0)=q_s
$$

and:

$$
q(1)=q_g
$$

The simplest requirement is feasibility.

But often we also want to minimize some path cost:

$$
\boxed{
J[q]
=
\int_0^1
c(q(s),q'(s))\,ds
}
$$

For example, if we minimize geometric path length:

$$
J
=
\int_0^1
\left\|
\frac{dq}{ds}
\right\|ds
$$

So path planning can be either:

- feasibility planning;
- optimal planning.

---

# 10–16 min — Configuration-Space Obstacles

We previously introduced configuration space.

Let us examine it more carefully.

For a two-joint robot:

$$
q=
\begin{bmatrix}
\theta_1\\
\theta_2
\end{bmatrix}
$$

Each point in the $(\theta_1,\theta_2)$ plane represents one complete robot posture.

Now suppose an obstacle is placed near the arm.

Many robot configurations cause one of the links to intersect the obstacle.

The set of all such configurations becomes:

$$
\mathcal C_{\text{obs}}
$$

The planner therefore operates in:

$$
\boxed{
\mathcal C_{\text{free}}
=
\mathcal C-\mathcal C_{\text{obs}}
}
$$

This transformation is conceptually powerful.

Instead of moving a complicated multi-link body through physical space, we move a single point through configuration space.

---

# 16–21 min — Why C-Space Is Difficult

For a planar 2R robot, C-space is two-dimensional and easy to visualize.

For a six-axis manipulator:

$$
q=
\begin{bmatrix}
q_1&q_2&q_3&q_4&q_5&q_6
\end{bmatrix}^{T}
$$

the configuration space is six-dimensional.

For a humanoid robot with 30 joints, the dimension may be around 30.

We cannot draw these spaces directly.

The main computational challenge becomes:

$$
\boxed{
\text{How can we search a very high-dimensional free space efficiently?}
}
$$

This motivates different classes of planning algorithms.

---

# 21–27 min — Main Families of Path-Planning Algorithms

We can classify path-planning methods broadly into:

### 1. Grid or graph-based methods

Examples:

- breadth-first search;
- Dijkstra;
- A*.

### 2. Geometric methods

Examples:

- visibility graphs;
- cell decomposition.

### 3. Artificial potential-field methods

The goal attracts the robot while obstacles repel it.

### 4. Sampling-based methods

Examples:

- PRM;
- RRT;
- RRT*.

### 5. Optimization-based methods

These directly optimize a path according to a cost function.

Different methods are suitable for different problems.

There is no single best planner for all robots and environments.

---

# 27–32 min — Grid Representation

Let us start with grid-based planning.

Suppose a mobile robot moves in two-dimensional space.

We discretize the environment into cells.

Each cell is classified as:

- free;
- occupied.

We can construct a graph:

$$
G=(V,E)
$$

where:

- each free cell is a node;
- edges connect neighboring cells.

For a square grid, we may allow:

- 4-connected motion;
- 8-connected motion.

The planner then searches this graph.

For high-dimensional manipulators, the same concept can theoretically be applied to joint space.

However, dimensionality quickly becomes a problem.

---

# 32–37 min — Breadth-First Search

The simplest graph search is breadth-first search, or BFS.

BFS explores nodes layer by layer away from the start.

For an unweighted graph, BFS finds a path with the minimum number of edges.

The procedure is conceptually:

1. place start node in a queue;
2. remove first node;
3. visit all unvisited neighbors;
4. store each node's parent;
5. continue until the goal is reached.

BFS is complete on a finite graph.

However, if the graph is large, it explores many unnecessary nodes.

This motivates cost-based search.

---

# 37–43 min — Dijkstra's Algorithm

Dijkstra's algorithm finds the minimum-cost path in a graph with nonnegative edge weights.

For each node $n$, define:

$$
g(n)
$$

as the cost from the start to node $n$.

Initially:

$$
g(q_s)=0
$$

and all other node costs are:

$$
g(n)=\infty
$$

At each step, we expand the unexplored node with minimum accumulated cost.

For an edge from $n$ to $m$, we update:

$$
\boxed{
g(m)
=
\min
\left[
g(m),
g(n)+c(n,m)
\right]
}
$$

This process continues until the goal is reached.

Dijkstra guarantees an optimal solution for nonnegative edge costs.

---

# 43–48 min — A* Search

Dijkstra's algorithm does not know where the goal is.

A* improves search efficiency by using a heuristic.

A* evaluates each node using:

$$
\boxed{
f(n)=g(n)+h(n)
}
$$

where:

- $g(n)$: actual cost from start to $n$;
- $h(n)$: estimated cost from $n$ to goal.

For a mobile robot in 2D, one simple heuristic is Euclidean distance:

$$
h(n)
=
\sqrt{
(x_n-x_g)^2+(y_n-y_g)^2
}
$$

A* expands nodes with the smallest $f(n)$.

So it combines:

$$
\text{cost already spent}
+
\text{estimated remaining cost}
$$

If the heuristic is admissible, meaning it never overestimates the true remaining cost, A* can preserve optimality.

---

# 48–53 min — A* Example

Suppose the robot moves on a grid.

The start is:

$$
S=(1,1)
$$

and goal is:

$$
G=(8,8)
$$

For one candidate node:

$$
n=(4,5)
$$

suppose accumulated cost is:

$$
g(n)=6
$$

and Euclidean distance to the goal is:

$$
h(n)
=
\sqrt{(8-4)^2+(8-5)^2}
=
5
$$

Then:

$$
f(n)=6+5=11
$$

Another node may have smaller $g$ but larger $h$.

A* balances progress already made and distance remaining.

This usually makes it much more efficient than Dijkstra for directed goal search.

---

# 53–58 min — A* Advantages and Limitations

Advantages:

- complete on finite graphs;
- optimal with an appropriate heuristic;
- intuitive;
- efficient for low-dimensional maps.

Limitations:

- requires discretization;
- memory usage can be large;
- high-dimensional manipulator configuration spaces become impractical.

So A* is very common for:

- mobile robots;
- occupancy-grid navigation.

But less attractive for direct planning in high-dimensional manipulator C-space.

---

# 58–64 min — Potential-Field Method

Now let us consider a very different idea.

The goal creates an attractive potential.

Obstacles create repulsive potentials.

Define:

$$
U(q)
=
U_{\text{att}}(q)
+
U_{\text{rep}}(q)
$$

The robot moves in the direction of decreasing potential:

$$
\boxed{
F(q)
=
-\nabla U(q)
}
$$

Think of the robot as a particle moving downhill in an artificial energy field.

The goal is a valley.

Obstacles are hills.

This method is simple and computationally fast.

---

# 64–69 min — Attractive Potential

A common attractive potential is:

$$
\boxed{
U_{\text{att}}(q)
=
\frac{1}{2}
k_{\text{att}}
\|q-q_g\|^2
}
$$

Then:

$$
F_{\text{att}}
=
-\nabla U_{\text{att}}
$$

so:

$$
\boxed{
F_{\text{att}}
=
-k_{\text{att}}
(q-q_g)
}
$$

This behaves like a spring pulling the robot toward the goal.

The farther the robot is from the goal, the stronger the attraction.

---

# 69–75 min — Repulsive Potential

For an obstacle, let:

$$
\rho(q)
$$

be the distance to the nearest obstacle.

One common repulsive potential is:

$$
U_{\text{rep}}(q)
=
\begin{cases}
\frac{1}{2}
k_{\text{rep}}
\left(
\frac{1}{\rho(q)}
-
\frac{1}{\rho_0}
\right)^2,
&
\rho(q)\le\rho_0
\\
0,
&
\rho(q)>\rho_0
\end{cases}
$$

where $\rho_0$ defines the obstacle's influence distance.

The repulsive force is:

$$
F_{\text{rep}}
=
-\nabla U_{\text{rep}}
$$

So obstacles push the robot away only when it gets close enough.

---

# 75–80 min — Local-Minimum Problem

Potential fields have a famous weakness.

The combined potential can contain a local minimum that is not the goal.

Then:

$$
\nabla U(q)=0
$$

even though:

$$
q\neq q_g
$$

The robot becomes trapped.

This can happen, for example, between multiple obstacles.

So potential fields are useful for:

- local obstacle avoidance;
- reactive motion.

But they may not guarantee a global solution.

Hybrid methods often combine global path planning with local potential-field avoidance.

---

# 80–85 min — Sampling-Based Planning

Now let us move to one of the most important modern approaches.

Sampling-based planners do not construct the entire configuration space.

Instead, they generate samples:

$$
q^{(1)},
q^{(2)},\ldots
$$

and test whether they are collision-free.

This is particularly effective for high-dimensional spaces.

Two fundamental methods are:

$$
\boxed{
\text{PRM}
}
$$

and:

$$
\boxed{
\text{RRT}
}
$$

Sampling-based planners rely heavily on collision checking.

---

# 85–91 min — Probabilistic Roadmap: PRM

PRM stands for:

**Probabilistic Roadmap Method.**

PRM is especially suitable when:

- the environment is mostly static;
- many planning queries will be made in the same environment.

PRM has two phases.

### Phase 1: Roadmap construction

Sample collision-free configurations:

$$
q_1,q_2,\ldots,q_N
$$

Then connect nearby samples using a simple local planner.

An edge is accepted if the connecting path is collision-free.

This creates a graph:

$$
G=(V,E)
$$

### Phase 2: Query

Connect:

$$
q_s
$$

and:

$$
q_g
$$

to the roadmap.

Then search the graph using Dijkstra or A*.

---

# 91–96 min — PRM Intuition

Imagine dropping many points randomly into free configuration space.

Then we connect nearby points if we can move between them safely.

Eventually, these points form a network through the free space.

When a new start and goal are given, the robot uses that network.

Advantages:

- good for repeated queries;
- works in high-dimensional spaces;
- relatively simple.

Disadvantages:

- roadmap construction can be expensive;
- narrow passages are difficult;
- quality depends strongly on sampling.

---

# 96–101 min — Narrow Passage Problem

Suppose two large free regions are connected by a very narrow corridor.

Random sampling is unlikely to place many samples inside that corridor.

Therefore, the roadmap may fail to connect the two regions.

This is called the **narrow-passage problem**.

Possible improvements include:

- obstacle-based sampling;
- bridge sampling;
- Gaussian sampling;
- increasing sample density.

This is an important general weakness of sampling-based planning.

---

# 101–107 min — Rapidly-Exploring Random Tree: RRT

RRT stands for:

**Rapidly-Exploring Random Tree.**

Unlike PRM, RRT grows a tree from the start configuration.

A basic RRT algorithm works as follows.

### Step 1

Initialize:

$$
T=\{q_s\}
$$

### Step 2

Sample a random configuration:

$$
q_{\text{rand}}
$$

### Step 3

Find the nearest node in the existing tree:

$$
q_{\text{near}}
=
\operatorname{Nearest}(T,q_{\text{rand}})
$$

### Step 4

Move a fixed step from $q_{\text{near}}$ toward $q_{\text{rand}}$:

$$
q_{\text{new}}
=
\operatorname{Steer}
(q_{\text{near}},q_{\text{rand}})
$$

### Step 5

If the new edge is collision-free, add $q_{\text{new}}$ to the tree.

Repeat until the goal is reached.

---

# 107–112 min — Why RRT Explores Quickly

RRT has an interesting property.

Large unexplored regions have a high probability of receiving random samples.

The tree therefore tends to grow rapidly toward unexplored space.

That is why it is called "rapidly-exploring."

The tree naturally expands its coverage without requiring a regular grid.

This makes RRT well suited for:

- high-dimensional spaces;
- complex robot arms;
- kinodynamic planning.

---

# 112–117 min — Goal Bias

Purely random sampling may spend too much time exploring irrelevant areas.

A simple improvement is goal bias.

With probability $p$, choose:

$$
q_{\text{rand}}=q_g
$$

Otherwise sample randomly.

For example:

$$
p=0.05
$$

might mean 5% of samples directly target the goal.

This encourages progress toward the goal while preserving exploration.

The exact value is application-dependent.

---

# 117–122 min — Bidirectional RRT

Another very useful improvement is to grow two trees.

One tree starts at:

$$
q_s
$$

and the other at:

$$
q_g
$$

Then the planner tries to connect them.

This is often called:

$$
\boxed{
\text{RRT-Connect}
}
$$

or a bidirectional RRT approach.

Why can it be faster?

Because each tree only needs to traverse part of the free space before meeting.

This is especially effective for many manipulator planning problems.

---

# 122–127 min — RRT Is Not Necessarily Optimal

A basic RRT usually finds a feasible path.

But that path can be poor.

It may contain:

- unnecessary turns;
- long detours;
- irregular geometry.

So:

$$
\boxed{
\text{RRT finds feasible paths efficiently, but not necessarily good paths.}
}
$$

This motivates either:

- post-processing;
- optimal RRT variants.

---

# 127–132 min — RRT*

RRT* modifies RRT to improve path cost over time.

After adding a new node, it examines nearby nodes.

It chooses the best parent according to accumulated cost.

Then it may rewire nearby branches through the new node if this reduces their cost.

The process is approximately:

1. sample;
2. steer;
3. find neighbors;
4. choose best parent;
5. add node;
6. rewire neighbors.

As the number of samples increases, RRT* has asymptotic optimality properties under suitable assumptions.

That means the path cost approaches the optimal value with increasing computation.

---

# 132–137 min — RRT vs RRT*

Compare:

### RRT

Primary objective:

$$
\text{Find a feasible path quickly}
$$

### RRT*

Primary objective:

$$
\text{Improve toward an optimal path}
$$

RRT is often faster for first solution.

RRT* spends more computation improving path quality.

The choice depends on whether the application values:

- speed of solution;
- path optimality.

---

# 137–142 min — Collision Checking Along an Edge

Suppose the planner proposes a connection:

$$
q_a\rightarrow q_b
$$

It is not enough to check only the endpoints.

The robot could collide somewhere in between.

A simple interpolation is:

$$
q(s)
=
(1-s)q_a+s q_b
$$

Then collision is checked at several values of $s$.

For example:

$$
s=0,\ 0.1,\ 0.2,\ldots,1
$$

Smaller step size improves safety but increases computation.

Advanced planners may use continuous collision detection.

---

# 142–147 min — Self-Collision

Manipulator planning requires checking not only robot-environment collision.

We must also consider self-collision.

Examples:

- wrist hits upper arm;
- elbow contacts base;
- tool cable interferes with another link.

So the collision function is more realistically:

$$
\text{Collision}(q)
=
\text{EnvironmentCollision}(q)
\lor
\text{SelfCollision}(q)
$$

This becomes especially important for:

- redundant robots;
- humanoids;
- snake-like manipulators.

---

# 147–152 min — Distance Metrics in Configuration Space

Sampling algorithms require a notion of "nearest."

For a simple robot, we may use:

$$
d(q_a,q_b)
=
\sqrt{
\sum_i
(q_{a,i}-q_{b,i})^2
}
$$

But this can be misleading.

Suppose one joint rotates the entire shoulder and another rotates only a small wrist.

A one-radian movement at the shoulder can move the tool much farther.

Therefore, we may use a weighted metric:

$$
\boxed{
d_W(q_a,q_b)
=
\sqrt{
(q_a-q_b)^T
W
(q_a-q_b)
}
}
$$

where $W$ weights important joints differently.

The choice of distance metric strongly affects sampling-based planning behavior.

---

# 152–157 min — Joint Periodicity

Revolute joints may be periodic.

For example:

$$
0^\circ
$$

and:

$$
360^\circ
$$

represent the same orientation.

So angle difference should not simply be:

$$
|\theta_1-\theta_2|
$$

For unrestricted revolute joints, a better wrapped distance is:

$$
\boxed{
d_\theta
=
\min
\left(
|\theta_1-\theta_2|,
2\pi-|\theta_1-\theta_2|
\right)
}
$$

This detail matters when computing nearest neighbors and path lengths.

---

# 157–162 min — Path Smoothing

Sampling-based paths often contain unnecessary corners.

A simple smoothing method is shortcutting.

Suppose the path contains points:

$$
q_0,q_1,\ldots,q_N
$$

Randomly choose two points:

$$
q_i,\ q_j
$$

If a direct connection between them is collision-free, replace the intermediate segment.

Repeat many times.

The result is often much shorter and smoother.

This is extremely common in practice.

---

# 162–167 min — Spline Smoothing

Another approach is to fit a smooth curve through path waypoints.

For example:

- cubic splines;
- B-splines;
- Bézier curves.

However, smoothing can introduce new collisions.

So after fitting a smooth curve, collision checking must be repeated.

This is an important practical rule:

$$
\boxed{
\text{Every modified path must be revalidated.}
}
$$

---

# 167–172 min — Planning with Manipulability Cost

Suppose a manipulator path is collision-free but passes near a singularity.

We may add a cost such as:

$$
J_{\text{sing}}
=
\int_0^1
\frac{1}
{w(q(s))+\varepsilon}
ds
$$

where:

$$
w(q)=\sqrt{\det(JJ^T)}
$$

Then the planner penalizes low-manipulability configurations.

A combined cost may be:

$$
J
=
w_LJ_{\text{length}}
+
w_SJ_{\text{sing}}
+
w_OJ_{\text{obstacle}}
$$

This gives more practical robot motions than pure path-length minimization.

---

# 172–177 min — Planning with Obstacle Clearance

Similarly, let:

$$
d_{\min}(q)
$$

be minimum distance from robot to obstacles.

We may penalize low clearance:

$$
J_{\text{clear}}
=
\int
\frac{1}
{d_{\min}(q)+\varepsilon}
ds
$$

Then paths passing very close to obstacles become expensive.

This improves robustness to:

- calibration error;
- sensor error;
- structural flexibility.

---

# 177–182 min — Workspace Planning vs C-Space Planning

Let us compare two approaches.

### Workspace planning

Plan the tool path directly in Cartesian space.

For example:

$$
p(s)
=
p_s+s(p_g-p_s)
$$

Advantages:

- intuitive;
- useful for process paths.

Problems:

- robot links may collide;
- IK branch may change;
- singularity may occur.

### C-space planning

Plan directly in:

$$
q(s)
$$

Advantages:

- entire robot posture represented;
- joint limits handled naturally;
- collisions can be checked for the full robot.

Disadvantages:

- less intuitive geometrically;
- high dimensional.

For general collision-free manipulator motion, C-space planning is usually more fundamental.

---

# 182–187 min — Planning Around a Workpiece

Consider a six-axis robot moving around a large fixture.

The tool may need to go from one side to the other.

A Cartesian straight line intersects the fixture.

A C-space planner may discover a path where the elbow swings around the top while the wrist changes orientation.

The resulting tool path may look curved.

That is acceptable because the goal is not necessarily a straight Cartesian line.

The goal is:

$$
\boxed{
\text{Reach the target safely and feasibly.}
}
$$

This is a good example of why manipulator path planning is fundamentally a whole-body problem.

---

# 187–192 min — Multiple IK Goal Configurations

Suppose the desired end-effector pose has several inverse-kinematic solutions:

$$
q_g^{(1)},q_g^{(2)},q_g^{(3)},\ldots
$$

Which should the planner use?

A better approach may be to let the planner consider all valid goal configurations.

One branch may require a long path around an obstacle.

Another may be directly reachable.

So planning and inverse kinematics should often be integrated.

The best Cartesian pose solution is not necessarily the nearest joint configuration.

---

# 192–197 min — Narrow Passage for Robot Arms

High-DOF robot arms frequently encounter narrow passages.

For example:

- reaching through a machine opening;
- inserting into a shelf;
- moving between fixtures.

The valid configuration set may be very small.

Uniform random sampling may rarely hit it.

This motivates specialized methods such as:

- constraint-biased sampling;
- goal-region sampling;
- workspace-guided sampling.

So planning efficiency depends heavily on exploiting problem structure.

---

# 197–202 min — Constraints on End-Effector Orientation

Suppose a robot carries a cup filled with liquid.

The end effector cannot rotate arbitrarily.

We may require:

$$
|\phi_{\text{tilt}}|
\le
\phi_{\max}
$$

This creates a constrained planning problem.

Similarly, during welding, the torch orientation relative to the seam must stay within a specified range.

The planner must then search only configurations satisfying:

$$
h(q)=0
$$

or:

$$
h(q)\le0
$$

for task constraints.

This can make the free configuration space much smaller.

---

# 202–207 min — Planning with Dynamic Feasibility

Although this section focuses on geometric path planning, we must remember that some paths may later be impossible to traverse dynamically.

For example, a path may require:

- excessive curvature;
- abrupt joint reversals;
- extreme joint speed.

So modern planning often considers dynamic feasibility early.

A path can be checked against:

$$
|\dot q_i|\le\dot q_{i,\max}
$$

$$
|\ddot q_i|\le\ddot q_{i,\max}
$$

and possibly:

$$
|\tau_i|\le\tau_{i,\max}
$$

This connects path planning to trajectory planning.

---

# 207–212 min — Comparison of Major Methods

Let us compare the methods qualitatively.

| Method | Main Strength | Main Weakness |
|---|---|---|
| Dijkstra | Optimal graph path | Large search |
| A* | Efficient directed graph search | High-dimensional grid problem |
| Potential field | Fast and reactive | Local minima |
| PRM | Good for repeated queries | Expensive roadmap construction |
| RRT | Fast feasible path search | Path quality often poor |
| RRT* | Improves toward optimal path | More computation |

There is no universal winner.

Algorithm choice depends on the task.

---

# 212–217 min — How Would We Select a Planner?

For a mobile robot in a known occupancy grid:

$$
\boxed{
\text{A*}
}
$$

may be very suitable.

For a manipulator making many motions in the same workcell:

$$
\boxed{
\text{PRM}
}
$$

may be effective.

For a high-DOF arm that needs one fast solution:

$$
\boxed{
\text{RRT-Connect}
}
$$

is often a reasonable approach.

For path-quality improvement:

$$
\boxed{
\text{RRT* or optimization}
}
$$

may be useful.

So planner selection should reflect:

- dimension;
- environment;
- query frequency;
- computation time;
- quality requirements.

---

# 217–222 min — Planning Pipeline for a Manipulator

A practical manipulator planning pipeline may look like:

1. receive start configuration;
2. receive desired tool pose;
3. compute valid IK goal configurations;
4. reject configurations violating joint limits;
5. check start and goals for collision;
6. run a path planner;
7. smooth the path;
8. verify collisions again;
9. verify singularity margin;
10. send path to trajectory generator.

Symbolically:

$$
\boxed{
q_s
\rightarrow
\{q_g\}
\rightarrow
\text{Planning}
\rightarrow
\text{Smoothing}
\rightarrow
\text{Validation}
\rightarrow
q(s)
}
$$

---

# 222–227 min — Path Validation

Before execution, the final path should be validated.

Checks include:

### Collision

$$
q(s)\in\mathcal C_{\text{free}}
$$

### Joint limits

$$
q_{\min}
\le
q(s)
\le
q_{\max}
$$

### Singularity margin

$$
\sigma_{\min}(J(q(s)))
\ge
\sigma_{\text{safe}}
$$

or another chosen measure.

### Continuity

The path should not contain discontinuous joint jumps.

### Tool constraints

The process orientation or position constraints must remain satisfied.

A path is not ready until all these checks pass.

---

# 227–232 min — Common Student Mistakes

Let us review frequent mistakes.

### Mistake 1: checking only start and goal

The connecting path must also be collision-free.

### Mistake 2: planning only the end-effector point

All robot links must be considered.

### Mistake 3: assuming random sampling guarantees fast success

Narrow passages can be difficult.

### Mistake 4: assuming RRT gives an optimal path

Basic RRT does not.

### Mistake 5: smoothing without collision rechecking

Smoothing can create a new collision.

### Mistake 6: ignoring multiple IK branches

Different goal configurations can produce very different path feasibility.

### Mistake 7: confusing path planning with trajectory planning

Time has not yet been assigned.

---

# 232–237 min — Engineering Perspective

A useful engineering principle is this:

The best path-planning algorithm is not always the most mathematically sophisticated one.

Industrial robot systems value:

- reliability;
- predictability;
- speed;
- ease of validation.

In a highly structured workcell, a simple carefully designed path may outperform a very complex online planner.

In an unstructured environment, however, online sampling-based planning may be essential.

Therefore, the planning method should match the uncertainty and complexity of the application.

---

# 237–240 min — Summary and Review Questions

Let us summarize.

The path-planning problem is:

$$
\boxed{
q(0)=q_s,\qquad q(1)=q_g
}
$$

subject to:

$$
\boxed{
q(s)\in\mathcal C_{\text{free}}
}
$$

A graph-based planner operates on:

$$
G=(V,E)
$$

Dijkstra minimizes accumulated path cost.

A* uses:

$$
\boxed{
f(n)=g(n)+h(n)
}
$$

Potential-field planning uses:

$$
\boxed{
F=-\nabla U
}
$$

PRM constructs a reusable roadmap.

RRT grows a tree rapidly into unexplored configuration space.

RRT* adds cost optimization and rewiring.

A practical manipulator path must also consider:

- joint limits;
- self-collision;
- obstacle clearance;
- singularities;
- task constraints.

The most important idea is:

$$
\boxed{
\text{Path planning finds a continuous, feasible geometric route through robot configuration space.}
}
$$

Please review these questions:

1. What is the formal path-planning problem?
2. What is the difference between $\mathcal C_{\text{obs}}$ and $\mathcal C_{\text{free}}$?
3. Why does grid planning become difficult for high-DOF robots?
4. How does Dijkstra's algorithm operate?
5. What is the role of the A* heuristic?
6. Under what condition can A* remain optimal?
7. What is an artificial potential field?
8. Why can potential-field methods become trapped?
9. What are the two phases of PRM?
10. Why is PRM suitable for repeated planning queries?
11. How does basic RRT grow its tree?
12. Why does RRT naturally explore large unexplored regions?
13. What is goal bias?
14. What is RRT-Connect?
15. How does RRT* differ from basic RRT?
16. Why must edges be collision-checked, not only nodes?
17. What is self-collision?
18. Why does the C-space distance metric matter?
19. Why should revolute-joint periodicity be considered?
20. What is path shortcutting?
21. Why must a smoothed path be rechecked?
22. How can manipulability be included in the planning cost?
23. Why should obstacle clearance be considered?
24. Why can different inverse-kinematic branches lead to very different planning results?
25. What is the narrow-passage problem?
26. How are task constraints included in path planning?
27. How would you choose between A*, PRM, RRT, and RRT*?

In the next section, **4-3. Robot Trajectory Planning**, we will add time to the path and derive practical motion profiles such as polynomial interpolation, cubic and quintic trajectories, trapezoidal velocity profiles, S-curve profiles, joint-space and Cartesian-space trajectories, and multi-joint synchronization.

## Prompt:
9/26/2026, 3:09:38 AM

next question, in more detail.

## Response:
9/26/2026, 3:09:39 AM

# Section 4-3. Robot Trajectory Planning

## Lecture duration: approximately 70 minutes

## 0–5 min — Opening and Learning Objectives

Good morning, everyone.

In the previous section, we studied **robot path planning**.

A path tells us where the robot should move.

Today, we add the missing element:

**time**.

This gives us **trajectory planning**.

The central distinction is:

$$
\boxed{
\text{Path}=q(s)
}
$$

while:

$$
\boxed{
\text{Trajectory}=q(t)
}
$$

A path answers:

> Through which configurations should the robot move?

A trajectory answers:

> At what time should the robot be at each configuration?

Therefore, trajectory planning determines:

$$
q(t),\quad \dot q(t),\quad \ddot q(t)
$$

and sometimes also:

$$
\dddot q(t)
$$

which is called jerk.

The trajectory must satisfy:

- position constraints;
- velocity constraints;
- acceleration constraints;
- sometimes jerk constraints;
- joint limits;
- actuator limits;
- synchronization requirements.

By the end of today's lecture, you should understand:

1. path versus trajectory;
2. boundary conditions;
3. polynomial interpolation;
4. cubic trajectories;
5. quintic trajectories;
6. trapezoidal velocity profiles;
7. S-curve motion;
8. multi-joint synchronization;
9. joint-space versus Cartesian trajectories;
10. trajectory feasibility and smoothness.

---

## 5–10 min — Why Trajectory Planning Is Necessary

Suppose a path planner gives us a sequence of joint positions:

$$
q_0,q_1,q_2,\ldots,q_N
$$

This is not enough to drive the robot.

The controller needs commands as a function of time.

For example:

$$
q_d(t)
$$

and usually:

$$
\dot q_d(t)
$$

and:

$$
\ddot q_d(t)
$$

Why?

Because a real actuator cannot change position instantaneously.

It has finite:

- speed;
- acceleration;
- torque.

So a physically meaningful robot motion must be time-parameterized.

A trajectory generator therefore converts:

$$
\boxed{
\text{Geometric Path}
\rightarrow
\text{Time-Dependent Motion}
}
$$

---

## 10–15 min — General Trajectory Requirements

A good trajectory should satisfy several conditions.

### 1. Position continuity

$$
q(t)
$$

should normally be continuous.

### 2. Velocity continuity

$$
\dot q(t)
$$

should also usually be continuous.

### 3. Acceleration continuity

For smoother and more advanced motion:

$$
\ddot q(t)
$$

should also be continuous.

### 4. Joint limits

$$
q_{\min}
\le q(t)
\le q_{\max}
$$

### 5. Velocity limits

$$
|\dot q_i(t)|
\le
\dot q_{i,\max}
$$

### 6. Acceleration limits

$$
|\ddot q_i(t)|
\le
\ddot q_{i,\max}
$$

Sometimes jerk is also limited:

$$
|\dddot q_i(t)|
\le
j_{i,\max}
$$

These limits protect:

- motors;
- gearboxes;
- structure;
- payload;
- process quality.

---

## 15–22 min — Boundary Conditions

Let us begin with a single joint.

Suppose we want the joint to move from:

$$
q(0)=q_0
$$

to:

$$
q(T)=q_f
$$

We may also specify:

$$
\dot q(0)=v_0
$$

$$
\dot q(T)=v_f
$$

and possibly:

$$
\ddot q(0)=a_0
$$

$$
\ddot q(T)=a_f
$$

The number of boundary conditions determines the polynomial order required.

For example:

- 4 conditions → cubic polynomial;
- 6 conditions → quintic polynomial.

This is a fundamental idea in trajectory design.

---

## 22–30 min — Cubic Polynomial Trajectory

A cubic polynomial is:

$$
\boxed{
q(t)=a_0+a_1t+a_2t^2+a_3t^3
}
$$

Differentiate:

$$
\dot q(t)
=
a_1+2a_2t+3a_3t^2
$$

and:

$$
\ddot q(t)
=
2a_2+6a_3t
$$

Suppose the boundary conditions are:

$$
q(0)=q_0
$$

$$
q(T)=q_f
$$

$$
\dot q(0)=0
$$

$$
\dot q(T)=0
$$

At $t=0$:

$$
a_0=q_0
$$

and:

$$
a_1=0
$$

The remaining equations are:

$$
q_f
=
q_0+a_2T^2+a_3T^3
$$

and:

$$
0
=
2a_2T+3a_3T^2
$$

Solving gives:

$$
\boxed{
a_2=
\frac{3(q_f-q_0)}{T^2}
}
$$

$$
\boxed{
a_3=
-\frac{2(q_f-q_0)}{T^3}
}
$$

Therefore:

$$
\boxed{
q(t)
=
q_0
+
3\frac{q_f-q_0}{T^2}t^2
-
2\frac{q_f-q_0}{T^3}t^3
}
$$

This is one of the most common basic trajectory equations.

---

## 30–35 min — Normalized Time Form

It is often useful to define normalized time:

$$
s=\frac{t}{T}
$$

where:

$$
0\le s\le1
$$

Then the cubic trajectory becomes:

$$
\boxed{
q(s)
=
q_0
+
(q_f-q_0)
(3s^2-2s^3)
}
$$

The corresponding velocity is:

$$
\dot q
=
\frac{q_f-q_0}{T}
(6s-6s^2)
$$

and acceleration is:

$$
\ddot q
=
\frac{q_f-q_0}{T^2}
(6-12s)
$$

This normalized form is convenient because the shape is independent of actual duration.

---

## 35–40 min — Cubic Trajectory Characteristics

The cubic trajectory has:

- continuous position;
- continuous velocity;
- finite acceleration.

But acceleration at the start and end is not necessarily zero.

For zero start and end velocity:

$$
\ddot q(0)
=
6\frac{q_f-q_0}{T^2}
$$

and:

$$
\ddot q(T)
=
-6\frac{q_f-q_0}{T^2}
$$

So the acceleration jumps from zero before motion to a finite value at motion start.

This means jerk is theoretically discontinuous.

For many applications, this is acceptable.

For high-speed precision robots, smoother trajectories may be preferred.

---

## 40–48 min — Quintic Polynomial Trajectory

A quintic polynomial is:

$$
q(t)
=
a_0+a_1t+a_2t^2+a_3t^3+a_4t^4+a_5t^5
$$

It can satisfy six boundary conditions.

A common set is:

$$
q(0)=q_0
$$

$$
q(T)=q_f
$$

$$
\dot q(0)=0
$$

$$
\dot q(T)=0
$$

$$
\ddot q(0)=0
$$

$$
\ddot q(T)=0
$$

The resulting normalized form is:

$$
\boxed{
q(s)
=
q_0
+
(q_f-q_0)
\left(
10s^3-15s^4+6s^5
\right)
}
$$

with:

$$
s=\frac{t}{T}
$$

This is sometimes called a minimum-jerk-like polynomial form in simple point-to-point motion contexts, though strictly speaking optimization criteria should be stated carefully.

---

## 48–53 min — Velocity and Acceleration of the Quintic

Differentiate:

$$
q(s)
=
q_0
+
\Delta q
(10s^3-15s^4+6s^5)
$$

where:

$$
\Delta q=q_f-q_0
$$

Then:

$$
\boxed{
\dot q
=
\frac{\Delta q}{T}
(30s^2-60s^3+30s^4)
}
$$

and:

$$
\boxed{
\ddot q
=
\frac{\Delta q}{T^2}
(60s-180s^2+120s^3)
}
$$

At both start and end:

$$
\dot q=0
$$

and:

$$
\ddot q=0
$$

So quintic interpolation is smoother than cubic interpolation.

---

## 53–58 min — Cubic vs Quintic

Let us compare.

### Cubic

Requires four boundary conditions.

Good for:

- simple point-to-point motion;
- moderate smoothness requirements.

### Quintic

Requires six boundary conditions.

Good for:

- zero initial and final acceleration;
- smoother motion;
- higher-quality robotic manipulation.

The trade-off is complexity.

In modern computation, the additional complexity is usually not a serious problem.

---

## 58–65 min — Trapezoidal Velocity Profile

Another widely used method is the trapezoidal velocity profile.

Instead of defining position directly with a polynomial, we define velocity in three phases:

1. constant acceleration;
2. constant velocity;
3. constant deceleration.

The velocity profile looks like a trapezoid.

Let acceleration magnitude be:

$$
a
$$

Maximum velocity:

$$
v_{\max}
$$

Acceleration time:

$$
t_a
$$

Then:

$$
v_{\max}=a t_a
$$

If the motion includes a constant-velocity phase of duration $t_c$, total time is:

$$
T=2t_a+t_c
$$

The total displacement is:

$$
\Delta q
=
\frac{1}{2}at_a^2
+
v_{\max}t_c
+
\frac{1}{2}at_a^2
$$

Therefore:

$$
\boxed{
\Delta q
=
at_a^2
+
v_{\max}t_c
}
$$

Since:

$$
v_{\max}=at_a
$$

we can solve for the timing.

---

## 65–70 min — Piecewise Equations for Trapezoidal Motion

During acceleration:

$$
0\le t\le t_a
$$

$$
\dot q(t)=at
$$

$$
q(t)=q_0+\frac{1}{2}at^2
$$

During constant velocity:

$$
t_a<t<T-t_a
$$

$$
\dot q(t)=v_{\max}
$$

and position grows linearly.

During deceleration:

$$
T-t_a\le t\le T
$$

the velocity decreases linearly to zero.

This profile is easy to implement and widely used in industrial motion systems.

---

## 70–75 min — Triangular Velocity Profile

What if the travel distance is too short to reach $v_{\max}$?

Then the constant-velocity phase disappears.

The profile becomes triangular.

So:

$$
t_c=0
$$

and:

$$
T=2t_a
$$

The displacement is:

$$
\Delta q=at_a^2
$$

Therefore:

$$
\boxed{
t_a=\sqrt{\frac{\Delta q}{a}}
}
$$

and peak velocity is:

$$
\boxed{
v_p=\sqrt{a\Delta q}
}
$$

This is important because not every move reaches the nominal maximum speed.

---

## 75–82 min — Jerk and S-Curve Profiles

Trapezoidal velocity has abrupt changes in acceleration.

Acceleration jumps from:

$$
0
$$

to:

$$
a
$$

instantaneously.

This means jerk:

$$
j=\frac{d\ddot q}{dt}
$$

contains impulses theoretically.

In real mechanical systems, abrupt acceleration changes can excite vibration.

Therefore, high-performance robots often use **S-curve profiles**.

An S-curve limits jerk.

Instead of changing acceleration instantly, acceleration ramps smoothly.

A typical motion may include:

1. jerk-up;
2. constant acceleration;
3. jerk-down;
4. constant velocity;
5. symmetric deceleration phases.

This improves mechanical smoothness.

---

## 82–87 min — Why Jerk Matters

Why should we care about jerk?

High jerk can cause:

- gearbox vibration;
- structural oscillation;
- payload disturbance;
- poor surface quality in process tasks;
- uncomfortable human interaction.

For example, if a robot carries a liquid-filled container, sudden acceleration changes can cause sloshing.

If a robot performs precision dispensing, high jerk can reduce process quality.

So:

$$
\boxed{
\text{Lower jerk}
\rightarrow
\text{Smoother mechanical motion}
}
$$

---

## 87–93 min — Multi-Joint Synchronization

Now consider a robot with several joints.

Suppose joint 1 requires:

$$
T_1=2\text{ s}
$$

joint 2 requires:

$$
T_2=3\text{ s}
$$

and joint 3 requires:

$$
T_3=1.5\text{ s}
$$

If each moves independently at maximum performance, they would finish at different times.

Usually, we want all joints to finish together.

So we choose:

$$
\boxed{
T=\max(T_1,T_2,T_3)
}
$$

In this example:

$$
T=3\text{ s}
$$

Then slower profiles are assigned to the joints that could finish earlier.

This is called synchronization.

---

## 93–98 min — Why Synchronization Is Important

Suppose a six-axis robot moves to a target pose.

If each joint stops at a different time, the end-effector path may be irregular.

Synchronized motion gives coordinated behavior.

Industrial robot controllers therefore typically compute time laws for all joints so they satisfy:

$$
q_i(T)=q_{i,f}
$$

at the same final time $T$.

This is especially important for point-to-point motion.

---

## 98–104 min — Joint-Space Trajectory Planning

In joint-space trajectory planning, we independently generate:

$$
q_i(t)
$$

for each joint.

Advantages:

- simple;
- respects joint limits naturally;
- efficient.

Disadvantage:

The end-effector path may not be a straight line in Cartesian space.

For many transfer operations, this is acceptable.

For example:

- pick-and-place;
- machine loading;
- repositioning.

Joint-space planning is often fast and robust.

---

## 104–110 min — Cartesian-Space Trajectory Planning

In Cartesian-space planning, we directly define tool motion.

For position:

$$
p(t)
$$

For orientation:

$$
R(t)
$$

Then inverse kinematics is used to obtain:

$$
q(t)
$$

This is useful when the tool must follow a specific geometric path.

Applications include:

- welding;
- painting;
- cutting;
- polishing;
- inspection.

A straight Cartesian position interpolation is:

$$
\boxed{
p(s)
=
(1-s)p_0+sp_f
}
$$

where:

$$
0\le s\le1
$$

Then $s$ is replaced by a time law $s(t)$.

---

## 110–115 min — Cartesian Orientation Interpolation

Position interpolation is straightforward.

Orientation interpolation is more difficult.

Simply interpolating Euler angles may produce undesirable behavior.

A common approach is to use:

- axis-angle interpolation;
- quaternion interpolation.

If the relative rotation from initial to final orientation is described by axis $k$ and angle $\theta_f$, we can define:

$$
\theta(t)=s(t)\theta_f
$$

and then construct:

$$
R(t)=R_0R(k,\theta(t))
$$

This gives a smooth rotational interpolation.

For quaternions, spherical linear interpolation, often called SLERP, is widely used.

---

## 115–120 min — Path Parameterization

A very useful concept is to separate geometry from timing.

Suppose a path is:

$$
q=q(s)
$$

with:

$$
0\le s\le1
$$

Then choose a timing law:

$$
s=s(t)
$$

So:

$$
\boxed{
q(t)=q(s(t))
}
$$

Then:

$$
\dot q
=
\frac{dq}{ds}\dot s
$$

and:

$$
\ddot q
=
\frac{d^2q}{ds^2}\dot s^2
+
\frac{dq}{ds}\ddot s
$$

This decomposition is powerful.

It means the same geometric path can be traversed with different timing laws.

---

## 120–126 min — Velocity and Acceleration Constraints Along a Path

Suppose:

$$
q=q(s)
$$

Then:

$$
\dot q_i
=
q_i'(s)\dot s
$$

Velocity limits require:

$$
|q_i'(s)\dot s|
\le
\dot q_{i,\max}
$$

Therefore:

$$
\dot s
\le
\frac{\dot q_{i,\max}}
{|q_i'(s)|}
$$

for each joint.

So the maximum allowable path speed is constrained by the most restrictive joint.

Similarly:

$$
\ddot q_i
=
q_i''(s)\dot s^2
+
q_i'(s)\ddot s
$$

must satisfy acceleration limits.

This leads to time-optimal path parameterization.

---

## 126–132 min — Time-Optimal Motion

Suppose the path is fixed.

We may want to minimize:

$$
\boxed{
T
}
$$

subject to:

$$
|\dot q_i|\le\dot q_{i,\max}
$$

$$
|\ddot q_i|\le\ddot q_{i,\max}
$$

and possibly:

$$
|\tau_i|\le\tau_{i,\max}
$$

This is a time-optimal trajectory problem.

In simple point-to-point motion, bang-bang or trapezoidal profiles may be close to time-optimal under acceleration and velocity limits.

For full robot dynamics, the problem becomes much more complex.

---

## 132–137 min — Torque Limits

A kinematically valid trajectory may still be dynamically impossible.

From robot dynamics:

$$
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
$$

Each actuator has a limit:

$$
|\tau_i|
\le
\tau_{i,\max}
$$

Therefore, if the trajectory is too aggressive, required torque may exceed motor capability.

One solution is to increase motion time $T$.

Because acceleration typically decreases as motion duration increases, torque demand also often decreases.

So:

$$
\boxed{
\text{Slower trajectory}
\rightarrow
\text{lower dynamic demand}
}
$$

though gravity torque remains.

---

## 137–142 min — Waypoints

Robots often move through intermediate points.

Suppose:

$$
q_0,\ q_1,\ q_2,\ldots,q_N
$$

are waypoints.

We must construct a smooth trajectory through them.

A naive approach that stops at every waypoint is inefficient.

Instead, we often use blending.

The robot begins turning toward the next segment before reaching the waypoint exactly.

This produces smoother motion.

Industrial robot programming commonly distinguishes:

- exact stop points;
- blended points.

---

## 142–147 min — Corner Blending

Imagine two line segments meeting at a sharp corner.

If the robot follows them exactly, velocity direction changes instantaneously.

This would require infinite acceleration theoretically.

So the corner must be rounded.

A blending curve may use:

- circular arcs;
- polynomial blends;
- splines.

The larger the blend radius, the smoother the motion.

But the robot deviates more from the exact waypoint.

Thus there is a trade-off:

$$
\boxed{
\text{Accuracy at waypoint}
\leftrightarrow
\text{Smoothness and speed}
}
$$

---

## 147–152 min — Cubic Splines

For multiple waypoints, cubic splines are widely used.

Each segment is a cubic polynomial.

The coefficients are chosen so that adjacent segments have continuous:

$$
q
$$

and:

$$
\dot q
$$

and often:

$$
\ddot q
$$

This provides smoother motion than independent point-to-point polynomials.

Spline interpolation is common in:

- robot motion;
- CNC machines;
- animation;
- path smoothing.

---

## 152–157 min — B-Splines and Bézier Curves

B-splines and Bézier curves are also useful.

A Bézier curve is controlled by control points.

A B-spline provides local control, meaning changing one control point affects only part of the curve.

Advantages include:

- smoothness;
- flexibility;
- useful geometric shaping.

However, trajectory planning still requires time parameterization.

A smooth geometric spline is not automatically dynamically feasible.

---

## 157–162 min — Example: Cubic Joint Motion

Let us solve a simple example.

Suppose:

$$
q_0=0^\circ
$$

$$
q_f=90^\circ
$$

and:

$$
T=3\text{ s}
$$

with zero initial and final velocity.

Convert:

$$
90^\circ=\frac{\pi}{2}\text{ rad}
$$

The cubic trajectory is:

$$
q(t)
=
3\frac{\Delta q}{T^2}t^2
-
2\frac{\Delta q}{T^3}t^3
$$

where:

$$
\Delta q=\frac{\pi}{2}
$$

So:

$$
q(t)
=
3\frac{\pi/2}{9}t^2
-
2\frac{\pi/2}{27}t^3
$$

Therefore:

$$
\boxed{
q(t)
=
\frac{\pi}{6}t^2
-
\frac{\pi}{27}t^3
}
$$

for:

$$
0\le t\le3
$$

We can differentiate this to obtain velocity and acceleration commands.

---

## 162–167 min — Peak Velocity in the Cubic Example

From:

$$
\dot q
=
\frac{\pi}{3}t
-
\frac{\pi}{9}t^2
$$

The peak occurs when:

$$
\ddot q=0
$$

Now:

$$
\ddot q
=
\frac{\pi}{3}
-
\frac{2\pi}{9}t
$$

Set equal to zero:

$$
\frac{\pi}{3}
=
\frac{2\pi}{9}t
$$

so:

$$
t=1.5\text{ s}
$$

At this time:

$$
\dot q_{\max}
=
\frac{\pi}{3}(1.5)
-
\frac{\pi}{9}(1.5)^2
$$

which gives:

$$
\dot q_{\max}
=
\frac{\pi}{4}
\text{ rad/s}
$$

approximately:

$$
0.785\text{ rad/s}
$$

This shows how trajectory equations allow us to verify actuator velocity limits before execution.

---

## 167–172 min — Checking Feasibility

For every planned trajectory, we should check:

$$
q(t)
$$

against position limits,

$$
\dot q(t)
$$

against velocity limits,

$$
\ddot q(t)
$$

against acceleration limits,

and potentially:

$$
\tau(t)
$$

against torque limits.

So the workflow is:

$$
\boxed{
\text{Generate}
\rightarrow
\text{Differentiate}
\rightarrow
\text{Check Constraints}
\rightarrow
\text{Adjust Timing}
}
$$

If constraints are violated, increasing $T$ often helps.

---

## 172–177 min — Trajectory Planning and Singularities

Cartesian trajectories can pass near singularities.

Since:

$$
\dot q=J^{-1}\dot x
$$

near singularity, joint velocities may become very large.

Therefore, a Cartesian tool motion that looks perfectly smooth may generate an infeasible joint trajectory.

This is another reason why trajectory generation must be combined with kinematic validation.

A planner should check:

$$
\sigma_{\min}(J(q(t)))
$$

or another singularity measure along the trajectory.

---

## 177–182 min — Trajectory Planning and Payload

Payload affects allowable acceleration.

A heavy payload increases:

- joint torque;
- structural deflection;
- braking distance.

So a trajectory appropriate for an unloaded robot may be too aggressive for a heavily loaded robot.

Modern industrial controllers may automatically reduce:

- acceleration;
- jerk;
- speed

based on payload settings.

This is a practical link between trajectory planning and dynamics.

---

## 182–187 min — Cartesian Linear Motion Example

Suppose the tool moves from:

$$
p_0=
\begin{bmatrix}
0.4\\
0.2\\
0.3
\end{bmatrix}
$$

to:

$$
p_f=
\begin{bmatrix}
0.8\\
0.5\\
0.3
\end{bmatrix}
$$

Define:

$$
p(s)
=
p_0+s(p_f-p_0)
$$

Then:

$$
p_f-p_0
=
\begin{bmatrix}
0.4\\
0.3\\
0
\end{bmatrix}
$$

So:

$$
p(s)
=
\begin{bmatrix}
0.4+0.4s\\
0.2+0.3s\\
0.3
\end{bmatrix}
$$

Now if we choose cubic timing:

$$
s(t)
=
3\left(\frac{t}{T}\right)^2
-
2\left(\frac{t}{T}\right)^3
$$

then the tool follows the same straight line with smooth start and stop.

---

## 187–192 min — Orientation Plus Position Trajectory

For a general Cartesian motion, we need both:

$$
p(t)
$$

and:

$$
R(t)
$$

So the desired pose is:

$$
\boxed{
T_d(t)
=
\begin{bmatrix}
R_d(t)&p_d(t)\\
0&1
\end{bmatrix}
}
$$

At each time:

$$
q_d(t)
=
f^{-1}(T_d(t))
$$

This is computationally more demanding than joint-space interpolation.

But it is necessary when tool geometry matters.

---

## 192–197 min — Real-Time Trajectory Generation

Sometimes the target changes during motion.

For example:

- visual tracking;
- collaborative motion;
- autonomous mobile manipulation.

Then the entire trajectory cannot be planned completely in advance.

The robot must update:

$$
q_d(t)
$$

online.

This is called real-time trajectory generation.

It must still respect:

- velocity limits;
- acceleration limits;
- jerk limits.

This is a major topic in modern robot control systems.

---

## 197–202 min — Emergency Stop and Trajectory Modification

If an obstacle appears, the robot may need to stop quickly.

But simply setting:

$$
\dot q=0
$$

instantaneously is impossible.

The robot needs a deceleration profile.

The stopping distance depends approximately on:

$$
d_{\text{stop}}
\propto
\frac{v^2}{2a_{\max}}
$$

for a simple constant-deceleration model.

So trajectory planning is also closely connected to safety.

Safe systems must account for physically achievable stopping behavior.

---

## 202–207 min — Common Student Mistakes

Let us discuss common errors.

### Mistake 1: confusing path with trajectory

Path is geometric; trajectory includes time.

### Mistake 2: choosing too short a motion time

This can violate speed, acceleration, or torque limits.

### Mistake 3: ignoring acceleration continuity

Abrupt acceleration can excite vibration.

### Mistake 4: interpolating Euler angles carelessly

Orientation interpolation may become irregular.

### Mistake 5: generating each joint independently without synchronization

The robot may not reach the final pose coherently.

### Mistake 6: assuming a smooth Cartesian trajectory implies a smooth joint trajectory

Singularities and IK branch changes can break this assumption.

### Mistake 7: smoothing without checking constraints again

Any modified trajectory must be revalidated.

---

## 207–212 min — Practical Selection of Trajectory Type

For simple point-to-point industrial motion:

$$
\boxed{
\text{Trapezoidal or S-curve}
}
$$

is common.

For smooth point-to-point interpolation:

$$
\boxed{
\text{Cubic or quintic polynomial}
}
$$

is useful.

For multi-waypoint smooth motion:

$$
\boxed{
\text{Spline interpolation}
}
$$

is appropriate.

For process paths:

$$
\boxed{
\text{Cartesian path + time scaling}
}
$$

is often required.

So the trajectory representation should match the task.

---

## 212–217 min — Relationship to Control

Trajectory planning generates reference signals:

$$
q_d(t)
$$

$$
\dot q_d(t)
$$

$$
\ddot q_d(t)
$$

The controller compares these with actual robot motion:

$$
q(t)
$$

$$
\dot q(t)
$$

and generates actuator torque:

$$
\tau(t)
$$

So:

$$
\boxed{
\text{Trajectory Planner}
\rightarrow
\text{Reference Motion}
\rightarrow
\text{Controller}
\rightarrow
\text{Robot}
}
$$

This is the direct bridge from Chapter 4 to Chapter 5.

---

## 217–220 min — Summary and Review Questions

Let us summarize.

A path is:

$$
\boxed{
q=q(s)
}
$$

A trajectory is:

$$
\boxed{
q=q(t)
}
$$

A cubic trajectory can satisfy position and velocity boundary conditions.

A quintic trajectory can also satisfy acceleration boundary conditions.

Trapezoidal velocity profiles contain:

$$
\boxed{
\text{Acceleration}
\rightarrow
\text{Constant Velocity}
\rightarrow
\text{Deceleration}
}
$$

S-curve profiles additionally limit jerk.

For multiple joints, synchronization is important.

Joint-space planning is simple but does not guarantee a desired Cartesian path.

Cartesian-space planning preserves tool geometry but requires inverse kinematics and singularity checks.

A fixed geometric path can be time-parameterized using:

$$
\boxed{
q(t)=q(s(t))
}
$$

with:

$$
\dot q=q'(s)\dot s
$$

and:

$$
\ddot q
=
q''(s)\dot s^2
+
q'(s)\ddot s
$$

Every trajectory should be checked against:

- position limits;
- velocity limits;
- acceleration limits;
- torque limits;
- singularities;
- collision constraints.

Please review these questions:

1. What is the difference between a path and a trajectory?
2. Why does a robot controller need $q_d(t)$, $\dot q_d(t)$, and often $\ddot q_d(t)$?
3. What boundary conditions can a cubic polynomial satisfy?
4. What additional conditions can a quintic polynomial satisfy?
5. Why is quintic interpolation smoother than cubic interpolation?
6. What is a trapezoidal velocity profile?
7. When does it become triangular?
8. What is jerk?
9. Why do S-curve profiles reduce vibration?
10. Why must multiple robot joints be synchronized?
11. What is the difference between joint-space and Cartesian-space trajectory planning?
12. Why can Cartesian interpolation be problematic near singularities?
13. What is path parameterization?
14. How do velocity constraints limit $\dot s$?
15. How do dynamic torque limits affect trajectory timing?
16. What is waypoint blending?
17. Why do sharp corners create acceleration problems?
18. When are cubic splines useful?
19. Why must trajectory feasibility be rechecked after smoothing?
20. How does trajectory planning connect directly to robot control?

With this section, we complete **Chapter 4: Robot Planning**.

The next section is **5-1. Overview of Robot Control**, where we begin to study how feedback, servo loops, stability, tracking error, PID/PD control, feedforward compensation, and robot dynamic models are used to make the physical robot follow the planned trajectory.

## Prompt:
9/26/2026, 3:14:03 AM

next question, in more detail.

## Response:
9/26/2026, 3:14:06 AM

# Section 5-1. Overview of Robot Control

## Lecture duration: approximately 70 minutes

Good morning, everyone.

We have now completed the chapters on robot mechanisms, kinematics, dynamics, and planning.

Up to this point, we have answered several important questions.

We asked:

$$
\text{Where is the robot?}
$$

That was kinematics.

We asked:

$$
\text{How fast is the robot moving?}
$$

That was velocity kinematics.

We asked:

$$
\text{What forces and torques are required?}
$$

That was dynamics.

We asked:

$$
\text{Where should the robot move?}
$$

That was planning.

Now we begin Chapter 5:

# Robot Control

The central question becomes:

> How do we make the real physical robot actually follow the desired motion?

That is the purpose of robot control.

A trajectory planner may produce an ideal reference:

$$
q_d(t),\quad \dot q_d(t),\quad \ddot q_d(t)
$$

But the real robot has:

- inertia;
- friction;
- gearbox elasticity;
- disturbances;
- payload variation;
- sensor noise;
- model uncertainty.

Therefore, if we simply send commands without feedback, the real motion will generally differ from the desired motion.

Control is the discipline that reduces this difference.

The most important conceptual loop is:

$$
\boxed{
\text{Reference}
\rightarrow
\text{Controller}
\rightarrow
\text{Robot}
\rightarrow
\text{Sensor}
\rightarrow
\text{Feedback}
}
$$

The main error is:

$$
\boxed{
e(t)=q_d(t)-q(t)
}
$$

The controller uses this error to generate actuator commands.

By the end of this lecture, you should understand the general architecture and objectives of robot control, the role of feedback, the main control loops, joint-space and Cartesian-space control, PID and PD control, feedforward control, dynamic compensation, stability, robustness, and the relationship between planning and control.

---

# 0–7 min — What Is Robot Control?

Let us begin with the definition.

Robot control is the process of generating actuator commands so that the robot behaves according to a desired reference.

That reference may be:

- position;
- velocity;
- trajectory;
- force;
- torque;
- impedance;
- interaction behavior.

For example, suppose we want a joint to move to:

$$
q_d=60^\circ
$$

The actual joint position is:

$$
q=55^\circ
$$

The error is:

$$
e=q_d-q=5^\circ
$$

The controller detects this error and increases motor torque in the appropriate direction.

As the joint approaches the target:

$$
e\rightarrow0
$$

the control effort is adjusted.

So the most basic control objective is:

$$
\boxed{
\lim_{t\rightarrow\infty}e(t)=0
}
$$

for a regulation problem.

For trajectory tracking, we want:

$$
q(t)\rightarrow q_d(t)
$$

and:

$$
\dot q(t)\rightarrow\dot q_d(t)
$$

as accurately as possible.

---

# 7–14 min — Open-Loop and Closed-Loop Control

Let us distinguish two fundamental control structures.

## Open-loop control

An open-loop system sends a command without measuring the output.

Conceptually:

$$
\boxed{
\text{Command}
\rightarrow
\text{Actuator}
\rightarrow
\text{Robot}
}
$$

There is no feedback.

For example, suppose we apply motor voltage for a certain amount of time and assume the joint reaches the desired position.

The problem is that disturbances or payload changes can produce large errors.

Open-loop control may be sufficient for some simple systems, but high-performance robots generally require closed-loop control.

## Closed-loop control

A closed-loop system measures the actual output.

The structure becomes:

$$
q_d
\rightarrow
\boxed{\text{Controller}}
\rightarrow
u
\rightarrow
\boxed{\text{Robot}}
\rightarrow
q
$$

with feedback:

$$
q\rightarrow\text{Controller}
$$

The error is:

$$
e=q_d-q
$$

This is called negative feedback.

Negative feedback is one of the foundations of modern robot control.

---

# 14–20 min — Why Feedback Is Necessary

Why is feedback so important?

Suppose the robot model predicts:

$$
\tau=10\text{ N m}
$$

is required to reach a certain position.

But the actual payload is heavier than expected.

Then 10 N·m may not be enough.

Without feedback, the robot stops short of the target.

With feedback, the position error remains nonzero, so the controller increases torque until the joint approaches the desired position.

Feedback helps compensate for:

- modeling error;
- friction;
- payload variation;
- external disturbance;
- wear;
- temperature change.

This gives us an important engineering principle:

$$
\boxed{
\text{Model predicts; feedback corrects.}
}
$$

---

# 20–27 min — Hierarchical Robot Control Architecture

A modern robot controller is normally hierarchical.

At the lowest level, there is current control.

Above that may be:

- torque control;
- velocity control;
- position control;
- trajectory control;
- task control.

A simplified hierarchy is:

$$
\boxed{\text{Task Controller}}
$$

$$
\downarrow
$$

$$
\boxed{\text{Trajectory Controller}}
$$

$$
\downarrow
$$

$$
\boxed{\text{Position Controller}}
$$

$$
\downarrow
$$

$$
\boxed{\text{Velocity Controller}}
$$

$$
\downarrow
$$

$$
\boxed{\text{Current/Torque Controller}}
$$

$$
\downarrow
$$

$$
\boxed{\text{Motor}}
$$

The lower-level loops usually run faster.

For example, conceptually:

- current loop: fastest;
- velocity loop: fast;
- position loop: slower;
- planning loop: much slower.

The exact numerical rates depend on the hardware.

The key point is that robot control is multi-layered.

---

# 27–34 min — Motor Torque and Current Control

For many electric servo motors, motor torque is approximately proportional to current:

$$
\boxed{
\tau_m=K_t i
}
$$

where:

- $\tau_m$: motor torque;
- $K_t$: torque constant;
- $i$: motor current.

Therefore, if the robot controller wants more torque, the drive commands more current.

This is why current control is typically the inner control loop.

The inner loop tries to make:

$$
i(t)\rightarrow i_d(t)
$$

Because current controls torque, this allows the outer control loops to treat torque as a controllable input.

So in advanced robot control, we often assume:

$$
\boxed{
\tau \approx \tau_d
}
$$

because the motor drive handles the fast electrical dynamics.

---

# 34–40 min — Position Control

Now consider position control.

The desired joint position is:

$$
q_d(t)
$$

and actual position is:

$$
q(t)
$$

Define position error:

$$
\boxed{
e(t)=q_d(t)-q(t)
}
$$

The simplest controller is proportional control:

$$
\boxed{
\tau=K_p e
}
$$

If the error is large, torque is large.

If the error is small, torque decreases.

However, pure proportional control is often insufficient.

The robot may oscillate or overshoot.

Therefore, we add damping through velocity feedback.

---

# 40–47 min — PD Control

A proportional-derivative controller is:

$$
\boxed{
\tau
=
K_p e
+
K_d\dot e
}
$$

where:

$$
e=q_d-q
$$

and:

$$
\dot e=\dot q_d-\dot q
$$

The proportional term behaves like a virtual spring.

The derivative term behaves like a virtual damper.

So we can interpret:

$$
K_p e
$$

as stiffness and:

$$
K_d\dot e
$$

as damping.

This gives an important physical interpretation:

$$
\boxed{
\text{PD control}
\approx
\text{virtual spring-damper}
}
$$

If the robot is displaced from the desired position, the virtual spring pulls it back.

If it moves too fast, the virtual damper reduces oscillation.

---

# 47–53 min — PID Control

A PID controller adds an integral term:

$$
\boxed{
u
=
K_p e
+
K_d\dot e
+
K_i\int e\,dt
}
$$

The integral term accumulates error over time.

Why is this useful?

Suppose a constant load causes a small persistent position error.

The proportional controller may settle with:

$$
e\neq0
$$

The integral term continues growing until the steady-state error is reduced.

The three terms have intuitive roles:

- $K_p$: present error;
- $K_i$: accumulated past error;
- $K_d$: rate of error change.

PID control is extremely common in industrial automation.

However, robot manipulators are nonlinear coupled systems, so advanced robot control often goes beyond simple PID.

---

# 53–58 min — Integral Windup

Integral control introduces a practical problem called **integral windup**.

Suppose the motor torque is limited:

$$
|\tau|\le\tau_{\max}
$$

but the controller demands more.

The actuator saturates.

Meanwhile:

$$
\int e\,dt
$$

may continue increasing.

When the robot finally approaches the target, the large stored integral term can cause overshoot.

This is windup.

Solutions include:

- integrator clamping;
- conditional integration;
- back-calculation anti-windup.

This is an important practical topic because actuator saturation always exists in real robots.

---

# 58–64 min — Independent Joint Control

One common approach is to control each robot joint separately.

For joint $i$:

$$
\tau_i
=
K_{p_i}e_i
+
K_{d_i}\dot e_i
$$

We treat the robot approximately as $n$ independent servo systems.

This is called **independent joint control**.

It is simple and widely used.

But remember the robot dynamics:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
$$

The joints are actually coupled.

So independent joint control treats coupling effects as disturbances.

This works reasonably well when:

- motion is not extremely fast;
- gear reduction is high;
- feedback gains are sufficient;
- coupling is relatively moderate.

We will study this in detail in Section 5-2.

---

# 64–70 min — Robot Dynamics as a Control Problem

Let us now connect the dynamics equation to control.

The robot dynamics is:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
=
\tau
}
$$

The input is:

$$
\tau
$$

The output may be:

$$
q
$$

Our control problem is to choose $\tau$ so that:

$$
q(t)\rightarrow q_d(t)
$$

This is difficult because the robot is:

- nonlinear;
- multivariable;
- dynamically coupled;
- configuration-dependent.

For example:

$$
M=M(q)
$$

So the effective inertia changes as the robot moves.

This is why robot control is more complex than controlling a single DC motor.

---

# 70–76 min — Feedforward Control

Feedback reacts after an error appears.

But if we have a good robot model, we can predict the required torque in advance.

This is called feedforward control.

Suppose the desired trajectory is:

$$
q_d,\quad
\dot q_d,\quad
\ddot q_d
$$

Then we can calculate approximately:

$$
\boxed{
\tau_{ff}
=
M(q_d)\ddot q_d
+
C(q_d,\dot q_d)\dot q_d
+
g(q_d)
}
$$

This torque is applied before large tracking error develops.

Then feedback is added:

$$
\boxed{
\tau
=
\tau_{ff}
+
K_p e
+
K_d\dot e
}
$$

This combination is much more powerful than feedback alone.

So:

$$
\boxed{
\text{Feedforward predicts}
+
\text{Feedback corrects}
}
$$

---

# 76–82 min — Gravity Compensation

A very common feedforward term is gravity compensation.

Suppose the robot moves slowly.

Then inertial and velocity-dependent effects may be small.

The dominant torque may be:

$$
g(q)
$$

So we command:

$$
\boxed{
\tau=g(q)+K_pe+K_d\dot e
}
$$

The gravity term supports the weight of the robot.

The PD terms correct motion error.

This can greatly improve control performance.

It is also used in hand-guiding modes.

If gravity is accurately compensated, the robot arm can feel almost weightless to an operator.

---

# 82–88 min — Computed-Torque or Inverse-Dynamics Control

A more complete model-based approach uses robot dynamics to cancel nonlinearities.

Start with:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
$$

Choose control torque:

$$
\boxed{
\tau
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
}
$$

where:

$$
v
=
\ddot q_d
+
K_d\dot e
+
K_p e
$$

Substitute into the robot dynamics.

Ideally:

$$
M(q)\ddot q
=
M(q)v
$$

so:

$$
\ddot q=v
$$

Therefore:

$$
\boxed{
\ddot e
+
K_d\dot e
+
K_p e
=
0
}
$$

The nonlinear robot behaves approximately like a set of linear second-order error systems.

This is the central idea of inverse-dynamics control.

We will study it in detail in Section 5-3.

---

# 88–94 min — Tracking Error Dynamics

The error equation:

$$
\ddot e
+
K_d\dot e
+
K_p e
=
0
$$

resembles a standard second-order system:

$$
\ddot e
+
2\zeta\omega_n\dot e
+
\omega_n^2e
=
0
$$

So we can choose:

$$
K_p=\omega_n^2
$$

and:

$$
K_d=2\zeta\omega_n
$$

for a simplified scalar case.

Here:

- $\omega_n$: desired natural frequency;
- $\zeta$: damping ratio.

For example:

$$
\zeta=1
$$

gives approximately critically damped behavior.

This connects robot control to classical control theory.

---

# 94–100 min — Stability

One of the most important questions in control is:

**Is the closed-loop system stable?**

A stable controller should not cause errors to grow without bound.

For a simple second-order error system:

$$
\ddot e
+
K_d\dot e
+
K_p e
=
0
$$

if:

$$
K_p>0
$$

and:

$$
K_d>0
$$

then the ideal linear error dynamics are stable.

For nonlinear robot systems, more rigorous stability analysis often uses Lyapunov methods.

A typical Lyapunov candidate might be:

$$
\boxed{
V
=
\frac{1}{2}\dot e^TM(q)\dot e
+
\frac{1}{2}e^TK_pe
}
$$

We try to prove:

$$
V>0
$$

and:

$$
\dot V\le0
$$

Then we can make conclusions about stability.

Lyapunov methods will become especially important in robust and adaptive control.

---

# 100–105 min — Regulation vs Tracking

Let us distinguish two control objectives.

## Regulation

Move the robot to a fixed target and hold it.

$$
q_d=\text{constant}
$$

Therefore:

$$
\dot q_d=0
$$

and:

$$
\ddot q_d=0
$$

Example:

Move the robot to a pick position and stop.

## Trajectory tracking

Follow a time-varying desired trajectory:

$$
q_d=q_d(t)
$$

Example:

Follow a welding seam.

Trajectory tracking is more demanding because the desired state continuously changes.

---

# 105–111 min — Joint-Space Control

In joint-space control, the controlled variables are:

$$
q
$$

The desired trajectory is:

$$
q_d(t)
$$

and the error is:

$$
e_q=q_d-q
$$

Advantages:

- direct use of encoder measurements;
- straightforward implementation;
- compatible with actuator coordinates.

However, many robot tasks are naturally specified in Cartesian space.

For example:

- keep the tool on a line;
- maintain a specified tool orientation;
- control contact force normal to a surface.

This motivates task-space control.

---

# 111–117 min — Cartesian-Space Control

Suppose the desired end-effector pose is:

$$
x_d
$$

and actual pose is:

$$
x
$$

Then:

$$
e_x=x_d-x
$$

for a simplified coordinate representation.

A Cartesian controller may generate a desired force:

$$
F_c
=
K_pe_x+K_d\dot e_x
$$

Then joint torques can be obtained using:

$$
\boxed{
\tau
=
J^T(q)F_c
}
$$

This relationship comes from the Jacobian transpose.

So Cartesian-space control creates a direct link between end-effector errors and joint torques.

However, orientation errors must be handled carefully.

---

# 117–123 min — Jacobian-Based Velocity Control

Another method is resolved-rate control.

Suppose desired Cartesian velocity is:

$$
\dot x_d
$$

We can choose:

$$
\boxed{
\dot q
=
J^\dagger
\left[
\dot x_d
+
K_pe_x
\right]
}
$$

The feedback term corrects Cartesian position error.

This approach is useful in:

- visual servoing;
- teleoperation;
- Cartesian motion control.

But near singularities, the pseudoinverse must be handled carefully.

Damped least squares is often used:

$$
J^\#
=
J^T(JJ^T+\lambda^2I)^{-1}
$$

---

# 123–129 min — Position Control vs Force Control

So far, we have mostly discussed position control.

But robots often interact physically with the environment.

Examples include:

- polishing;
- grinding;
- assembly;
- surgery;
- surface following.

In these tasks, position alone is not enough.

We may need to control contact force:

$$
F\rightarrow F_d
$$

This leads to force control.

The central distinction is:

$$
\boxed{
\text{Free Space}
\rightarrow
\text{Position Control}
}
$$

and:

$$
\boxed{
\text{Contact Task}
\rightarrow
\text{Force/Interaction Control}
}
$$

We will study force control in Section 5-6.

---

# 129–135 min — Impedance Concept

An important bridge between position and force control is **impedance control**.

Instead of forcing the robot to exactly follow a position, we control its mechanical relationship to external force.

A desired behavior may be:

$$
\boxed{
M_d\ddot e
+
D_d\dot e
+
K_d e
=
F_{\text{ext}}
}
$$

This makes the robot behave like a virtual:

- mass;
- damper;
- spring.

For human-robot interaction, this is extremely useful.

A robot with very high virtual stiffness feels rigid.

A robot with lower stiffness can yield when pushed.

---

# 135–141 min — Disturbances and Model Uncertainty

Real robot models are never exact.

Suppose our model is:

$$
M(q),\quad
C(q,\dot q),\quad
g(q)
$$

but the actual robot has:

$$
M+\Delta M
$$

$$
C+\Delta C
$$

$$
g+\Delta g
$$

The differences may come from:

- payload uncertainty;
- friction variation;
- parameter errors;
- flexible links;
- unmodeled gearbox effects.

A good controller must tolerate such uncertainty.

This motivates **robust control**, which we will study in Section 5-4.

---

# 141–147 min — Robust Control Concept

A robust controller is designed to maintain acceptable performance despite bounded uncertainty.

Conceptually:

$$
\boxed{
\text{Nominal Model}
+
\text{Uncertainty}
+
\text{Disturbance}
}
$$

must still produce stable tracking.

Robust methods may include:

- sliding-mode control;
- $H_\infty$ methods;
- disturbance observers;
- robust feedback design.

The main idea is not to identify every parameter perfectly.

Instead, we design the controller to tolerate some modeling error.

---

# 147–153 min — Adaptive Control Concept

Adaptive control takes another approach.

Instead of assuming uncertain parameters are fixed and bounded, the controller estimates them online.

Suppose the unknown payload mass is:

$$
m
$$

The controller maintains an estimate:

$$
\hat m(t)
$$

and updates it during operation.

So:

$$
\boxed{
\text{Adaptive Control}
=
\text{Control Law}
+
\text{Parameter Adaptation}
}
$$

This is useful when robot parameters change significantly.

We will study adaptive control in Section 5-5.

---

# 153–158 min — Servo Stiffness

Consider a simple position controller:

$$
\tau=K_p(q_d-q)
$$

If an external torque:

$$
\tau_{\text{ext}}
$$

pushes against the joint, equilibrium approximately satisfies:

$$
K_p e
=
\tau_{\text{ext}}
$$

Therefore:

$$
e
=
\frac{\tau_{\text{ext}}}{K_p}
$$

A larger $K_p$ gives smaller displacement under external force.

So $K_p$ can be interpreted as servo stiffness.

But increasing $K_p$ too much can cause:

- oscillation;
- noise sensitivity;
- actuator saturation.

Therefore, higher gain is not always better.

---

# 158–164 min — Control Bandwidth

Control bandwidth describes how quickly the control system can respond to changing commands or disturbances.

A higher bandwidth generally gives:

- faster response;
- better tracking of high-frequency references.

But it may also increase sensitivity to:

- sensor noise;
- structural vibration;
- unmodeled dynamics.

A robot arm contains flexible structural modes.

If the controller bandwidth approaches those frequencies, vibration may be excited.

Therefore, controller design must account for the physical robot.

---

# 164–170 min — Sensor Feedback

What information does a robot controller use?

Typical feedback signals include:

- joint position;
- joint velocity;
- motor current;
- torque;
- force/torque sensor data;
- IMU data;
- vision.

The most fundamental sensor is the joint encoder.

Position:

$$
q(t)
$$

is measured directly.

Velocity may be measured or estimated:

$$
\dot q
\approx
\frac{q(k)-q(k-1)}{\Delta t}
$$

But numerical differentiation amplifies noise.

Therefore, velocity estimation often uses filtering or observers.

---

# 170–176 min — Sampling and Digital Control

Modern robot controllers are digital.

The controller does not operate continuously.

It samples at discrete times:

$$
t_k=kT_s
$$

where:

$$
T_s
$$

is the sampling period.

The discrete control loop is:

1. read sensors;
2. compute error;
3. calculate control command;
4. update actuator command;
5. wait until next sample.

If $T_s$ is too large, control quality deteriorates.

The sampling frequency should be sufficiently faster than the dynamics being controlled.

This is a fundamental implementation issue.

---

# 176–181 min — Delay

Real control systems also contain delay.

Sources include:

- sensor processing;
- communication;
- computation;
- network transmission.

A delay can be represented as:

$$
u(t-T_d)
$$

Large delay reduces stability margins.

This is especially important in:

- networked robots;
- teleoperation;
- vision-based control.

Therefore, robot control architecture must be designed with real-time constraints.

---

# 181–186 min — Actuator Saturation

Real motors have finite capability.

Torque is limited:

$$
|\tau_i|
\le
\tau_{i,\max}
$$

Velocity is limited:

$$
|\dot q_i|
\le
\dot q_{i,\max}
$$

Current is also limited.

If the controller demands more than the actuator can provide, the command saturates.

This can lead to:

- tracking error;
- integrator windup;
- instability in poorly designed controllers.

So control design cannot ignore actuator limits.

---

# 186–191 min — Noise and Filtering

Sensors contain noise.

Suppose encoder measurement is:

$$
q_m=q+n
$$

where $n$ is noise.

If we differentiate this to estimate velocity, noise can become much larger.

Filtering can reduce noise, but filtering also introduces delay.

So there is a trade-off:

$$
\boxed{
\text{More filtering}
\rightarrow
\text{less noise}
+
\text{more delay}
}
$$

This is a common control-engineering compromise.

---

# 191–196 min — Disturbance Observer Concept

A disturbance observer tries to estimate unknown disturbance torque.

Suppose the model predicts:

$$
\tau_{\text{model}}
$$

but the measured system behaves as if another torque exists.

We estimate:

$$
\hat\tau_d
$$

and compensate it.

Conceptually:

$$
\boxed{
\text{Model}
+
\text{Measurement}
\rightarrow
\text{Disturbance Estimate}
\rightarrow
\text{Compensation}
}
$$

This can improve rejection of:

- friction;
- unknown loads;
- external disturbances.

---

# 196–201 min — Control Performance Measures

How do we judge controller quality?

Common criteria include:

### Tracking error

$$
e(t)=q_d-q
$$

### RMS error

$$
\boxed{
e_{\text{RMS}}
=
\sqrt{
\frac{1}{T}
\int_0^T e^2(t)\,dt
}
}
$$

### Maximum error

$$
e_{\max}
=
\max_t |e(t)|
$$

### Settling time

How long before the response remains close to the target?

### Overshoot

How far does the response go beyond the target?

### Control effort

$$
\int_0^T \tau^T\tau\,dt
$$

A good controller balances accuracy, speed, smoothness, and actuator effort.

---

# 201–207 min — Position Regulation Example

Let us consider a single rotary joint.

Suppose the simplified dynamics are:

$$
I\ddot q+b\dot q=\tau
$$

Use PD control:

$$
\tau=K_p(q_d-q)-K_d\dot q
$$

For constant $q_d$:

$$
e=q_d-q
$$

so:

$$
\dot e=-\dot q
$$

and:

$$
\ddot e=-\ddot q
$$

Substituting, we obtain approximately:

$$
I\ddot e
+
(b+K_d)\dot e
+
K_pe
=
0
$$

This shows clearly that:

- $K_p$ increases restoring stiffness;
- $K_d$ increases damping.

---

# 207–212 min — Gain Tuning

How should $K_p$ and $K_d$ be selected?

For a simplified second-order joint:

$$
I\ddot e
+
K_d\dot e
+
K_pe
=
0
$$

compare with:

$$
\ddot e
+
2\zeta\omega_n\dot e
+
\omega_n^2e
=
0
$$

Then approximately:

$$
\boxed{
K_p=I\omega_n^2
}
$$

and:

$$
\boxed{
K_d=2\zeta\omega_n I
}
$$

This gives a systematic starting point.

In practice, coupling, friction, sampling, and flexible modes require further adjustment.

---

# 212–217 min — Control and Mechanical Design

Control performance depends strongly on mechanical design.

A controller cannot completely eliminate problems caused by:

- severe backlash;
- low stiffness;
- excessive friction;
- resonance;
- weak actuators.

For example, if transmission backlash is large, increasing position gain may create oscillation around the backlash zone.

Therefore:

$$
\boxed{
\text{Good Robot Performance}
=
\text{Good Mechanism}
+
\text{Good Sensors}
+
\text{Good Control}
}
$$

This is a key engineering principle.

---

# 217–222 min — Control and Planning

Planning and control must also be compatible.

Suppose the trajectory planner commands:

$$
\ddot q_d
$$

larger than physically achievable.

No controller can make the robot follow it.

Therefore, planning should respect:

- velocity limits;
- acceleration limits;
- torque limits.

We can represent the relationship as:

$$
\boxed{
\text{Planning}
\rightarrow
\text{Feasible Reference}
\rightarrow
\text{Control}
\rightarrow
\text{Physical Motion}
}
$$

A controller should not be expected to solve an infeasible planning problem.

---

# 222–227 min — Control Architecture for a Six-Axis Robot

Let us consider a practical six-axis industrial robot.

The high-level planner produces:

$$
q_d(t)
$$

The motion controller calculates joint commands.

Each joint has a servo drive.

The servo drive contains:

- position loop;
- velocity loop;
- current loop.

The encoder measures:

$$
q_i
$$

The drive controls motor current.

The gearbox converts motor torque to joint torque.

So a practical signal chain is:

$$
\boxed{
q_d
\rightarrow
\text{Position Loop}
\rightarrow
\dot q_d
\rightarrow
\text{Velocity Loop}
\rightarrow
i_d
\rightarrow
\text{Current Loop}
\rightarrow
\text{Motor}
}
$$

This cascaded structure is common in servo systems.

---

# 227–232 min — Safety and Control

Control design is also related to safety.

A robot may have software limits on:

- speed;
- joint position;
- torque;
- Cartesian workspace.

For collaborative systems, the controller may also monitor:

- collision torque;
- external force;
- speed and separation.

A safe controller must respond predictably to faults.

Examples include:

- emergency stop;
- controlled stop;
- brake engagement;
- torque limitation.

So robot control is not only about accuracy.

It also contributes to safe behavior.

---

# 232–237 min — Main Families of Robot Control

The remaining sections of Chapter 5 will study several major control approaches.

### Section 5-2: Independent Joint Control

Each joint is controlled approximately separately.

### Section 5-3: Inverse Dynamics Control

The nonlinear dynamics model is used to compensate robot coupling.

### Section 5-4: Robust Control

The controller is designed to tolerate uncertainty and disturbances.

### Section 5-5: Adaptive Control

The controller estimates unknown parameters online.

### Section 5-6: Force Control

The robot controls interaction with the environment.

These methods represent a natural progression from simple servo control to advanced interaction control.

---

# 237–242 min — Comparison of Main Control Ideas

Let us organize them conceptually.

Independent joint control:

$$
\boxed{
\tau_i
=
K_{p_i}e_i
+
K_{d_i}\dot e_i
}
$$

Inverse-dynamics control:

$$
\boxed{
\tau
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
}
$$

Robust control:

$$
\boxed{
\text{Nominal Control}
+
\text{Robust Compensation}
}
$$

Adaptive control:

$$
\boxed{
\text{Controller}
+
\text{Online Parameter Estimation}
}
$$

Force control:

$$
\boxed{
F\rightarrow F_d
}
$$

Each approach addresses a different control problem.

---

# 242–247 min — Common Student Mistakes

Let us discuss some common misunderstandings.

### Mistake 1: assuming planning and control are the same

Planning generates the desired motion.

Control makes the real robot follow it.

### Mistake 2: thinking feedback eliminates the need for a model

Feedback is powerful, but a good model can significantly improve performance.

### Mistake 3: thinking high gain is always better

Very high gains can excite vibration, amplify noise, and saturate actuators.

### Mistake 4: ignoring actuator limits

No controller can generate unlimited torque.

### Mistake 5: ignoring sampling and delay

A digital robot controller operates in real time, not in an ideal continuous world.

### Mistake 6: treating robot joints as perfectly independent

The dynamics are coupled.

### Mistake 7: using position control for every task

Contact tasks may require force or impedance control.

---

# 247–252 min — A Complete Robot Control Loop

Let us now assemble the whole architecture.

The user or planner specifies a task.

The planner generates:

$$
q_d(t),\quad
\dot q_d(t),\quad
\ddot q_d(t)
$$

The robot controller compares desired and measured states.

The dynamic model provides feedforward compensation.

The feedback controller corrects errors.

The actuator drive regulates current.

The motor creates torque.

The mechanism moves.

Sensors measure the result.

So the complete loop is:

$$
\boxed{
\text{Task}
\rightarrow
\text{Planning}
\rightarrow
\text{Reference}
\rightarrow
\text{Control}
\rightarrow
\text{Actuation}
\rightarrow
\text{Robot}
\rightarrow
\text{Sensing}
\rightarrow
\text{Feedback}
}
$$

This is the central architecture of robot control.

---

# 252–257 min — Engineering Example: Pick-and-Place

Suppose a six-axis robot must pick up a component.

The path planner generates a trajectory:

$$
q_d(t)
$$

The actual robot experiences:

- gravity;
- gearbox friction;
- payload inertia.

If we use only open-loop commands, tracking errors may appear.

A controller may use:

$$
\tau
=
g(q)
+
K_pe
+
K_d\dot e
$$

For faster motion, we may add full dynamic compensation:

$$
\tau
=
M(q)\ddot q_d
+
C(q,\dot q)\dot q
+
g(q)
+
K_pe
+
K_d\dot e
$$

This demonstrates how the theory connects directly to real robot operation.

---

# 257–262 min — Engineering Example: Human Interaction

Now suppose a collaborative robot is being guided by hand.

Very stiff position control would resist the operator.

Instead, we may reduce stiffness or use impedance control.

The robot might be commanded to behave like:

$$
M_d\ddot x
+
D_d\dot x
+
K_dx
=
F_h
$$

where:

$$
F_h
$$

is human-applied force.

Now the robot moves compliantly in response to the operator.

This shows that the appropriate controller depends strongly on the task.

---

# 262–267 min — Summary of Control Objectives

Robot controllers may therefore have different objectives:

### Position regulation

$$
q\rightarrow q_d
$$

### Trajectory tracking

$$
q(t)\rightarrow q_d(t)
$$

### Velocity control

$$
\dot q\rightarrow\dot q_d
$$

### Force control

$$
F\rightarrow F_d
$$

### Impedance control

$$
F_{\text{ext}}
\leftrightarrow
x
$$

### Hybrid control

Some directions are position controlled while others are force controlled.

Understanding the task is therefore the first step in selecting a controller.

---

# 267–270 min — Final Summary and Review Questions

Let us finish by summarizing the main ideas.

Robot control is the process of generating actuator commands so that the physical robot follows a desired behavior.

The basic error is:

$$
\boxed{
e=q_d-q
}
$$

The basic feedback architecture is:

$$
\boxed{
\text{Reference}
\rightarrow
\text{Controller}
\rightarrow
\text{Robot}
\rightarrow
\text{Feedback}
}
$$

A simple PD controller is:

$$
\boxed{
\tau
=
K_pe
+
K_d\dot e
}
$$

A PID controller adds:

$$
K_i\int e\,dt
$$

A model-based controller may use:

$$
\boxed{
\tau
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
}
$$

with:

$$
v=
\ddot q_d+K_d\dot e+K_pe
$$

Robot control can be organized in:

- joint space;
- Cartesian space;
- position control;
- velocity control;
- force control;
- impedance control.

And the major advanced control problems include:

- uncertainty;
- disturbances;
- adaptation;
- contact interaction.

The most important concept to remember is:

$$
\boxed{
\text{Planning defines the desired motion; control causes the real robot to follow it.}
}
$$

For review, consider the following questions:

1. What is robot control?
2. What is the difference between open-loop and closed-loop control?
3. Why is feedback necessary in robotics?
4. What is a cascaded servo architecture?
5. Why is current control usually an inner loop?
6. What is the physical interpretation of proportional gain?
7. What is the physical interpretation of derivative gain?
8. Why is integral action useful?
9. What is integral windup?
10. What is independent joint control?
11. Why are robot joints dynamically coupled?
12. What is feedforward control?
13. What is gravity compensation?
14. What is inverse-dynamics control?
15. What are tracking error dynamics?
16. What is the difference between regulation and trajectory tracking?
17. What is the difference between joint-space and Cartesian-space control?
18. How does the Jacobian transpose appear in Cartesian control?
19. Why are singularities important in Cartesian control?
20. What is impedance control?
21. What is the difference between robust and adaptive control?
22. What is control bandwidth?
23. Why can high feedback gains be harmful?
24. Why must actuator saturation be considered?
25. How do sampling and delay affect digital robot control?
26. Why does trajectory planning need to respect control and actuator limitations?
27. Why can no controller completely compensate for poor mechanical design?

The next section is **5-2. Robot Independent Joint Control**, where we will derive single-joint servo models in more detail, study cascaded position/velocity loops, PD/PID control, gravity disturbance, gain selection, coupling effects, gear-ratio influence, actuator saturation, and the limitations of treating a multi-axis robot as independent joints.

## Prompt:
9/26/2026, 3:18:26 AM

next question, in more detail.

## Response:
9/26/2026, 3:18:30 AM

# Section 5-2. Robot Independent Joint Control

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous section, we introduced the overall architecture of robot control.

Today, we study one of the most important practical control approaches used in industrial robots:

# Independent Joint Control

The central idea is simple.

A robot with $n$ joints is physically a coupled nonlinear system, but we often design a separate servo controller for each joint.

So instead of treating the robot immediately as one complicated multivariable system, we approximate it as:

$$
\boxed{
\text{Robot}
\approx
n\text{ independent servo axes}
}
$$

For joint $i$, we consider:

$$
q_i,\quad
\dot q_i,\quad
\tau_i
$$

and design a controller such as:

$$
\boxed{
\tau_i
=
K_{p_i}(q_{d_i}-q_i)
+
K_{d_i}(\dot q_{d_i}-\dot q_i)
}
$$

This method is simple, robust, easy to implement, and still extremely important in practical robotics.

However, it is only an approximation because the actual robot dynamics are coupled:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
$$

Today, we will study when independent joint control works, how to design it, and where its limitations appear.

---

# 0–5 min — Learning Objectives

By the end of this lecture, you should be able to:

1. explain the concept of independent joint control;
2. derive a simplified single-joint robot model;
3. understand motor and gearbox dynamics;
4. explain nested position, velocity, and current loops;
5. design proportional and PD position controllers;
6. understand PID control and gravity disturbance rejection;
7. interpret controller gains physically;
8. analyze natural frequency and damping;
9. understand coupling terms as disturbances;
10. explain why independent joint control performs well in many industrial robots;
11. understand its limitations for high-speed and low-reduction robots.

---

# 5–10 min — Why Control Each Joint Independently?

Consider a six-axis industrial robot.

The true dynamics are:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
=
\tau
$$

This is a six-dimensional nonlinear coupled equation.

Joint 1 motion affects joint 2.

Joint 2 motion affects joint 1.

The inertia matrix changes with configuration.

Gravity changes continuously.

From a theoretical viewpoint, it seems that the controller should solve the complete nonlinear model continuously.

But historically and practically, many robots have been controlled successfully using separate joint servo loops.

Why?

Several reasons.

First, high gear reduction can reduce the apparent influence of coupling at the motor side.

Second, strong local feedback can reject moderate coupling disturbances.

Third, independent control is simple and computationally inexpensive.

Fourth, servo drives are naturally organized axis by axis.

Therefore:

$$
\boxed{
\text{Complex coupled robot}
\rightarrow
\text{approximately independent servo joints}
}
$$

is often a useful engineering approximation.

---

# 10–15 min — Full Dynamics and Independent Approximation

For joint $i$, the complete robot dynamics can conceptually be written as:

$$
\tau_i
=
M_{ii}(q)\ddot q_i
+
\sum_{j\neq i}M_{ij}(q)\ddot q_j
+
h_i(q,\dot q)
+
g_i(q)
$$

where $h_i$ contains velocity-dependent terms.

We can rearrange this as:

$$
\boxed{
\tau_i
=
J_i(q)\ddot q_i
+
d_i(t)
}
$$

where:

$$
J_i(q)=M_{ii}(q)
$$

is the dominant effective joint inertia, and:

$$
d_i(t)
$$

contains everything else:

- inertial coupling;
- Coriolis effects;
- centrifugal effects;
- gravity;
- friction;
- external disturbances.

Independent joint control treats $d_i(t)$ largely as a disturbance.

This is the central approximation.

---

# 15–21 min — Simplified Single-Joint Mechanical Model

Let us develop a single-joint model.

Suppose the joint has equivalent inertia:

$$
J
$$

viscous damping:

$$
B
$$

and motor torque:

$$
\tau
$$

Then:

$$
\boxed{
J\ddot q+B\dot q=\tau-\tau_L
}
$$

where:

$$
\tau_L
$$

represents load disturbance.

This is a second-order mechanical system.

If we ignore damping temporarily:

$$
J\ddot q=\tau
$$

Therefore:

$$
\ddot q=\frac{\tau}{J}
$$

This means motor torque directly produces angular acceleration.

The controller must regulate this motion.

---

# 21–27 min — Motor Dynamics

For an electric servo motor, torque is approximately:

$$
\boxed{
\tau_m=K_t i
}
$$

where:

- $K_t$: motor torque constant;
- $i$: current.

The electrical equation for a DC-like motor model is:

$$
V
=
Ri+L\frac{di}{dt}+K_e\omega_m
$$

where:

- $V$: applied voltage;
- $R$: winding resistance;
- $L$: inductance;
- $K_e\omega_m$: back EMF.

The servo drive usually controls current very quickly.

Therefore, from the outer-loop perspective, we can often approximate:

$$
i\approx i_d
$$

and hence:

$$
\tau_m\approx K_t i_d
$$

This allows position and velocity controllers to command torque indirectly.

---

# 27–32 min — Gearbox Effect

Most industrial robot joints use a reducer.

Let the reduction ratio be:

$$
N=\frac{\omega_m}{\omega_j}
$$

where:

- $\omega_m$: motor speed;
- $\omega_j$: joint speed.

Then:

$$
\omega_m=N\omega_j
$$

Ideally, joint torque is approximately:

$$
\tau_j
=
\eta N\tau_m
$$

where $\eta$ is gearbox efficiency.

The gearbox therefore:

- reduces speed;
- increases torque.

But it also changes reflected inertia.

The load inertia reflected to the motor side is approximately:

$$
\boxed{
J_{L,m}
=
\frac{J_L}{N^2}
}
$$

while motor inertia reflected to the joint side scales approximately as:

$$
\boxed{
J_{m,j}
=
N^2J_m
}
$$

depending on the chosen reference side.

This is an important reason high-reduction robots can often be controlled approximately axis by axis.

---

# 32–38 min — Cascaded Servo Structure

A practical industrial servo commonly uses nested loops.

The architecture is approximately:

$$
\boxed{
\text{Position Loop}
\rightarrow
\text{Velocity Loop}
\rightarrow
\text{Current Loop}
}
$$

The current loop is fastest.

The velocity loop is slower.

The position loop is slower again.

Why?

Because each outer loop assumes the inner loop responds quickly.

For example:

- position controller generates desired velocity;
- velocity controller generates desired torque/current;
- current controller generates voltage commands.

This is called **cascade control**.

---

# 38–44 min — Inner Current Loop

The current loop tries to make:

$$
i\rightarrow i_d
$$

A PI current controller may be used:

$$
V
=
K_{pi}(i_d-i)
+
K_{ii}
\int(i_d-i)dt
$$

Because:

$$
\tau_m=K_ti
$$

controlling current is nearly equivalent to controlling motor torque.

So the inner loop provides a controlled torque actuator to the higher-level loops.

This greatly simplifies outer-loop design.

---

# 44–49 min — Velocity Loop

The velocity controller compares:

$$
\omega_d
$$

and:

$$
\omega
$$

Define:

$$
e_\omega=\omega_d-\omega
$$

A PI velocity controller may be:

$$
\boxed{
\tau_d
=
K_{pv}e_\omega
+
K_{iv}
\int e_\omega dt
}
$$

The integral term helps reject constant load torque.

The velocity loop is important because it provides damping and regulates motion smoothly.

---

# 49–55 min — Position Loop

The position controller compares:

$$
q_d
$$

and:

$$
q
$$

with:

$$
e_q=q_d-q
$$

A simple proportional position loop may generate desired velocity:

$$
\boxed{
\dot q_d^{*}
=
K_{pp}e_q
}
$$

This desired velocity is then sent to the velocity loop.

An alternative architecture directly generates torque using PD control:

$$
\boxed{
\tau
=
K_pe_q+K_d\dot e_q
}
$$

Both structures are common conceptually.

---

# 55–62 min — PD Joint Control

Let us analyze PD control more carefully.

Suppose the joint dynamics are:

$$
J\ddot q+B\dot q=\tau
$$

Choose:

$$
\tau
=
K_p(q_d-q)
+
K_d(\dot q_d-\dot q)
$$

For regulation:

$$
q_d=\text{constant}
$$

so:

$$
\dot q_d=0
$$

Define:

$$
e=q_d-q
$$

Then:

$$
\dot e=-\dot q
$$

$$
\ddot e=-\ddot q
$$

Substituting gives:

$$
\boxed{
J\ddot e
+
(B+K_d)\dot e
+
K_pe
=
0
}
$$

This is a standard second-order system.

---

# 62–67 min — Natural Frequency and Damping

Divide by $J$:

$$
\ddot e
+
\frac{B+K_d}{J}\dot e
+
\frac{K_p}{J}e
=
0
$$

Compare with:

$$
\ddot e
+
2\zeta\omega_n\dot e
+
\omega_n^2e
=
0
$$

Therefore:

$$
\boxed{
\omega_n
=
\sqrt{\frac{K_p}{J}}
}
$$

and:

$$
\boxed{
\zeta
=
\frac{B+K_d}
{2\sqrt{JK_p}}
}
$$

This gives a very useful physical interpretation.

Increasing $K_p$:

- increases natural frequency;
- usually increases response speed;
- increases servo stiffness.

Increasing $K_d$:

- increases damping;
- reduces oscillation;
- can reduce overshoot.

---

# 67–72 min — Gain Selection Example

Suppose joint inertia is:

$$
J=2\text{ kg m}^2
$$

We want:

$$
\omega_n=10\text{ rad/s}
$$

Then:

$$
K_p=J\omega_n^2
$$

so:

$$
K_p=2(10)^2
$$

$$
\boxed{
K_p=200\text{ N m/rad}
}
$$

Suppose desired damping ratio is:

$$
\zeta=1
$$

and physical damping is small.

Then:

$$
K_d
\approx
2\zeta\omega_nJ
$$

Therefore:

$$
K_d
=
2(1)(10)(2)
$$

$$
\boxed{
K_d=40\text{ N m s/rad}
}
$$

This gives a reasonable theoretical starting point.

---

# 72–77 min — Why Not Use Very Large Gains?

Students often ask:

Why not simply make:

$$
K_p\rightarrow\infty
$$

Then error should become zero.

In reality, very high gain causes problems.

These include:

- actuator saturation;
- encoder noise amplification;
- gearbox vibration;
- structural resonance;
- reduced stability margin;
- sensitivity to sampling delay.

A real robot is not perfectly rigid.

At high frequency, flexible modes appear.

So controller bandwidth must remain compatible with mechanical dynamics.

This is an essential practical lesson:

$$
\boxed{
\text{High gain is not automatically good control.}
}
$$

---

# 77–83 min — Gravity as a Disturbance

Consider a vertical joint.

Its simplified equation may be:

$$
J\ddot q+B\dot q+g(q)=\tau
$$

Suppose we use only PD control:

$$
\tau=K_pe-K_d\dot q
$$

At static equilibrium:

$$
\dot q=0
$$

$$
\ddot q=0
$$

Therefore:

$$
g(q)=K_pe
$$

so:

$$
\boxed{
e=\frac{g(q)}{K_p}
}
$$

Thus gravity creates steady-state position error.

Increasing $K_p$ reduces the error but does not eliminate it completely.

This motivates:

- integral control;
- gravity compensation.

---

# 83–89 min — Integral Control

Add an integral term:

$$
\boxed{
\tau
=
K_pe
+
K_d\dot e
+
K_i\int e\,dt
}
$$

If a constant disturbance causes persistent error, the integral grows until enough torque is produced to cancel the disturbance.

Therefore, integral action can eliminate steady-state error caused by constant or slowly varying loads.

But it can also introduce:

- slower settling;
- overshoot;
- windup.

So $K_i$ must be chosen carefully.

---

# 89–95 min — Gravity Compensation

Instead of letting the integrator discover the gravity torque, we can use the robot model.

Choose:

$$
\boxed{
\tau
=
g(q)
+
K_pe
+
K_d\dot e
}
$$

If the gravity model is accurate, the first term supports the robot's weight.

Then the feedback controller only needs to correct remaining errors.

This usually gives better performance.

For a single link:

$$
g(q)
=
mgl_c\cos q
$$

So:

$$
\tau
=
mgl_c\cos q
+
K_pe
+
K_d\dot e
$$

is much more effective than PD alone for a vertical arm.

---

# 95–101 min — Friction Compensation

Real joints contain friction.

A simple model is:

$$
\tau_f
=
B_f\dot q
+
\tau_c\operatorname{sgn}(\dot q)
$$

We may add a feedforward compensation:

$$
\tau
=
\tau_{\text{feedback}}
+
\hat\tau_f
$$

where:

$$
\hat\tau_f
$$

is the estimated friction torque.

This can improve low-speed tracking.

However, friction models are never perfect.

Coulomb friction changes with:

- temperature;
- lubrication;
- wear;
- load.

Therefore, feedback is still required.

---

# 101–107 min — Multi-Joint Robot as Independent Axes

Now return to an $n$-joint robot.

Independent joint control applies:

$$
\boxed{
\tau_i
=
K_{p_i}e_i
+
K_{d_i}\dot e_i
+
K_{i_i}\int e_i dt
}
$$

for:

$$
i=1,\ldots,n
$$

In matrix form:

$$
\boxed{
\tau
=
K_pe
+
K_d\dot e
+
K_i\int e\,dt
}
$$

where gains are often diagonal:

$$
K_p
=
\begin{bmatrix}
K_{p1}&0&\cdots\\
0&K_{p2}&\cdots\\
\vdots&\vdots&\ddots
\end{bmatrix}
$$

This means there are no explicit cross-joint feedback terms.

Each joint controller uses mainly its own error.

---

# 107–113 min — Dynamic Coupling as Disturbance

But the true dynamics contain:

$$
M_{ij}(q)\ddot q_j
$$

for:

$$
i\neq j
$$

as well as velocity coupling.

So for joint $i$, we can write:

$$
J_i(q)\ddot q_i
=
\tau_i-d_i
$$

where $d_i$ represents coupling disturbance.

If the robot moves slowly, $d_i$ may be moderate.

If the robot moves quickly, coupling becomes more important.

Therefore:

$$
\boxed{
\text{Independent joint control works best when coupling is relatively small or feedback is strong enough to reject it.}
}
$$

---

# 113–118 min — Effect of Robot Configuration

The effective joint inertia changes with robot posture.

For example, when an arm is extended, the shoulder sees larger reflected inertia than when the arm is folded.

So:

$$
J_{\text{eff}}
=
J_{\text{eff}}(q)
$$

If the controller gains are fixed, the closed-loop dynamics change with posture.

Recall:

$$
\omega_n
=
\sqrt{\frac{K_p}{J_{\text{eff}}}}
$$

If $J_{\text{eff}}$ increases, natural frequency decreases.

So the robot response may be faster in some configurations and slower in others.

This is one limitation of fixed-gain independent joint control.

---

# 118–124 min — Gain Scheduling

One solution is **gain scheduling**.

Instead of using one fixed gain, we change gains according to operating condition.

For example:

$$
K_p=K_p(q)
$$

and:

$$
K_d=K_d(q)
$$

If effective inertia increases, gains may be adjusted.

This provides some adaptation to robot posture without using a full nonlinear controller.

Gain scheduling is simpler than full inverse-dynamics control.

---

# 124–129 min — Disturbance Rejection

Suppose an external torque suddenly acts:

$$
\tau_d
$$

The joint equation becomes:

$$
J\ddot q+B\dot q
=
\tau+\tau_d
$$

The feedback controller senses resulting position and velocity error and produces corrective torque.

Higher loop gain generally improves low-frequency disturbance rejection.

But again, increasing gains excessively causes other problems.

Control design is always a compromise among:

- tracking;
- disturbance rejection;
- stability;
- noise;
- actuator limits.

---

# 129–135 min — Tracking a Moving Reference

For trajectory tracking:

$$
q_d=q_d(t)
$$

A simple PD controller is:

$$
\tau
=
K_p(q_d-q)
+
K_d(\dot q_d-\dot q)
$$

But if the desired acceleration is large, the controller must first observe some tracking error before generating enough torque.

Therefore, tracking can be improved by adding acceleration feedforward:

$$
\boxed{
\tau
=
J_{\text{nom}}\ddot q_d
+
K_pe
+
K_d\dot e
}
$$

This is a simple form of feedforward control.

A more complete version leads toward inverse-dynamics control.

---

# 135–140 min — Velocity Feedforward

In cascaded servo systems, position commands may include desired velocity feedforward.

Suppose the position controller output is:

$$
\dot q_c
=
K_pe
+
\dot q_d
$$

The term:

$$
K_pe
$$

corrects error.

The term:

$$
\dot q_d
$$

anticipates desired motion.

Without velocity feedforward, the position loop may need a finite error to generate motion.

With feedforward, tracking lag can be reduced.

---

# 140–145 min — Acceleration Feedforward

Similarly, torque command can include:

$$
\tau_{ff}=J_{\text{nom}}\ddot q_d
$$

This provides the torque required for nominal acceleration.

Then feedback handles:

- model error;
- coupling;
- disturbance.

The concept is:

$$
\boxed{
\text{Desired Acceleration}
\rightarrow
\text{Predicted Torque}
}
$$

plus:

$$
\boxed{
\text{Tracking Error}
\rightarrow
\text{Corrective Torque}
}
$$

This combination is common in high-performance servo control.

---

# 145–150 min — Actuator Saturation

Suppose the controller requests:

$$
\tau_c=150\text{ N m}
$$

but the actuator limit is:

$$
\tau_{\max}=100\text{ N m}
$$

Then actual torque is:

$$
\tau=100\text{ N m}
$$

The system is saturated.

This changes the closed-loop dynamics.

Consequences may include:

- larger error;
- slower response;
- integral windup.

So controller design must respect:

$$
|\tau_i|\le\tau_{i,\max}
$$

Similarly:

$$
|\dot q_i|
\le
\dot q_{i,\max}
$$

must be considered.

---

# 150–155 min — Anti-Windup

If PID control is used during saturation, the integral term may continue increasing.

A simple anti-windup strategy is to stop integration when:

- actuator is saturated;
- error would drive saturation further.

Another strategy is back-calculation.

Conceptually:

$$
\boxed{
\text{Anti-windup prevents the integrator from storing unrealistic control demand.}
}
$$

This greatly improves recovery from saturation.

---

# 155–160 min — Encoder Quantization and Noise

Real joint position is measured by an encoder.

Suppose resolution is:

$$
\Delta q
$$

Then the measured position is quantized.

Velocity estimated by:

$$
\dot q
\approx
\frac{q_k-q_{k-1}}{T_s}
$$

can become noisy, especially at low speed.

Derivative feedback can therefore amplify measurement noise.

Practical systems may use:

- filtered velocity;
- observers;
- motor-drive speed estimates.

This is another reason why theoretical PD control must be adapted carefully in real hardware.

---

# 160–165 min — Mechanical Resonance

A robot joint is not perfectly rigid.

A simplified flexible transmission model may contain:

- motor inertia $J_m$;
- load inertia $J_L$;
- torsional stiffness $K_s$.

This creates a resonance frequency approximately related to:

$$
\omega_r
\sim
\sqrt{
K_s
\left(
\frac{1}{J_m}
+
\frac{1}{J_L}
\right)
}
$$

If controller bandwidth approaches this resonance, vibration can occur.

Therefore, servo gains cannot be increased indefinitely.

Mechanical stiffness places a practical limit on control bandwidth.

---

# 165–170 min — Advantages of Independent Joint Control

Let us summarize the advantages.

Independent joint control is:

- simple;
- modular;
- easy to tune;
- computationally inexpensive;
- compatible with commercial servo drives;
- robust enough for many industrial applications.

Each axis can be designed and tested separately.

If one servo drive is replaced, the architecture remains largely unchanged.

This modularity is a major industrial advantage.

---

# 170–175 min — Limitations

However, independent joint control has important limitations.

### 1. Dynamic coupling is not explicitly compensated.

### 2. Performance changes with configuration.

### 3. High-speed tracking may be inaccurate.

### 4. Heavy payload variation can degrade performance.

### 5. Low-reduction direct-drive robots may show strong coupling.

### 6. Precise Cartesian tracking may require better multivariable control.

These limitations motivate the next section:

**inverse dynamics control**.

---

# 175–180 min — When Is Independent Joint Control Appropriate?

It is particularly suitable when:

- gear ratios are relatively high;
- robot motion is moderate;
- high absolute model accuracy is unnecessary;
- servo bandwidth is adequate;
- industrial reliability is prioritized.

It becomes less attractive when:

- the robot moves very fast;
- coupling is strong;
- the manipulator is lightweight and backdrivable;
- precise dynamic tracking is required;
- payload changes significantly.

So controller selection depends on robot architecture and performance requirements.

---

# 180–185 min — Practical Example: Vertical Joint

Consider one vertical rotary joint with:

$$
J=1.5\text{ kg m}^2
$$

gravity disturbance:

$$
\tau_g=20\text{ N m}
$$

and proportional gain:

$$
K_p=100\text{ N m/rad}
$$

If only proportional control is used, static equilibrium gives:

$$
K_pe=\tau_g
$$

Therefore:

$$
e=\frac{20}{100}
$$

$$
e=0.2\text{ rad}
$$

which is about:

$$
11.46^\circ
$$

This is a large error.

Now if gravity compensation adds:

$$
20\text{ N m}
$$

directly, the PD controller no longer needs to support this nominal load.

Tracking improves dramatically.

This example shows the value of simple model-based feedforward even in independent joint control.

---

# 185–190 min — Practical Example: Two Joint Interaction

Suppose joint 1 holds a position while joint 2 moves rapidly.

Because of coupling, joint 2 acceleration can create a disturbance torque at joint 1.

If joint 1 uses independent control, its feedback loop observes a position deviation and corrects it.

So the sequence is:

$$
\text{Joint 2 acceleration}
\rightarrow
\text{coupling torque}
\rightarrow
\text{joint 1 error}
\rightarrow
\text{feedback correction}
$$

A full inverse-dynamics controller would instead predict much of that coupling torque before the error develops.

This illustrates the main difference between the two approaches.

---

# 190–195 min — Independent Joint Control in Matrix Form

We can write a diagonal controller as:

$$
\boxed{
\tau
=
K_pe
+
K_d\dot e
}
$$

where:

$$
K_p=\operatorname{diag}
(K_{p1},K_{p2},\ldots,K_{pn})
$$

and:

$$
K_d=\operatorname{diag}
(K_{d1},K_{d2},\ldots,K_{dn})
$$

Notice there are no terms such as:

$$
K_{p12}e_2
$$

in joint 1's controller.

That is why it is called independent or decentralized joint control.

---

# 195–200 min — Stability Intuition

For one joint, PD control creates:

$$
J\ddot e+(B+K_d)\dot e+K_pe=0
$$

If:

$$
J>0,\quad
K_p>0,\quad
B+K_d>0
$$

the simplified system is stable.

For a full robot, coupling complicates the proof.

But if coupling effects remain bounded and local servo loops are sufficiently well designed, good practical stability can often be obtained.

This explains why independent servo control has historically been so successful.

---

# 200–205 min — Tuning Procedure

A practical conceptual tuning process is:

1. start with low gains;
2. increase proportional gain until response is sufficiently fast;
3. increase derivative or velocity gain to obtain damping;
4. add integral action only when necessary;
5. test across multiple robot configurations;
6. test with representative payloads;
7. verify saturation and vibration margins.

The important point is:

Do not tune only at one robot posture.

Because effective inertia changes with configuration.

---

# 205–210 min — Relation to Trajectory Planning

Suppose the controller can track accurately only below:

$$
|\dot q_i|
<
\dot q_{\text{safe}}
$$

and:

$$
|\ddot q_i|
<
\ddot q_{\text{safe}}
$$

Then trajectory planning must respect those limits.

If the planner commands motion beyond the servo capability, tracking error increases.

Therefore:

$$
\boxed{
\text{Trajectory Design}
\leftrightarrow
\text{Servo Capability}
}
$$

must be coordinated.

Control and planning cannot be designed completely independently.

---

# 210–215 min — Comparison With Inverse Dynamics

Let us compare today's method with the next method.

### Independent joint control

$$
\tau
=
K_pe+K_d\dot e
$$

plus perhaps gravity or simple feedforward.

The controller relies heavily on feedback.

### Inverse dynamics control

$$
\tau
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
$$

The controller explicitly compensates nonlinear coupling.

Independent control is simpler.

Inverse-dynamics control is more model-dependent but can give better high-speed tracking.

---

# 215–220 min — Key Engineering Perspective

There is an important lesson here.

A theoretically more sophisticated controller is not automatically better in every industrial situation.

Independent joint control has major advantages:

- reliability;
- simplicity;
- ease of commissioning;
- local fault isolation;
- compatibility with standard servo hardware.

If the required accuracy and speed are achieved, a simpler controller may be preferable.

Engineering is not about maximizing mathematical complexity.

It is about meeting performance requirements reliably.

---

# 220–225 min — Common Student Mistakes

Let us review some common misunderstandings.

### Mistake 1: assuming the joints are physically independent

They are not. Only the controllers are treated independently.

### Mistake 2: ignoring gravity

Vertical axes can have large steady-state error without compensation.

### Mistake 3: thinking $K_p$ should simply be made as large as possible

Large gain can excite vibration and noise.

### Mistake 4: ignoring gearbox dynamics

Gear ratio affects torque, speed, inertia, stiffness, and resonance.

### Mistake 5: ignoring actuator saturation

The servo cannot generate unlimited torque.

### Mistake 6: differentiating noisy encoder data without filtering

This can make derivative feedback noisy.

### Mistake 7: tuning at one configuration only

Robot inertia changes with posture.

---

# 225–230 min — Final Summary

Let us summarize today's section.

Independent joint control treats the multi-axis robot approximately as a collection of separate servo systems.

The simplified joint model is:

$$
\boxed{
J\ddot q+B\dot q=\tau-\tau_L
}
$$

A PD joint controller is:

$$
\boxed{
\tau
=
K_pe
+
K_d\dot e
}
$$

For a simplified joint, the closed-loop error equation is:

$$
\boxed{
J\ddot e
+
(B+K_d)\dot e
+
K_pe
=
0
}
$$

The approximate natural frequency is:

$$
\boxed{
\omega_n
=
\sqrt{\frac{K_p}{J}}
}
$$

and damping ratio is:

$$
\boxed{
\zeta
=
\frac{B+K_d}
{2\sqrt{JK_p}}
}
$$

Gravity can be compensated using:

$$
\boxed{
\tau
=
g(q)+K_pe+K_d\dot e
}
$$

PID control adds:

$$
K_i\int e\,dt
$$

to remove persistent steady-state errors.

The real robot remains dynamically coupled, so independent joint control treats many coupling terms as disturbances.

Its main strengths are:

$$
\boxed{
\text{Simplicity}
+
\text{Modularity}
+
\text{Reliability}
}
$$

Its main weakness is that it does not explicitly compensate the full nonlinear robot dynamics.

For review, consider these questions:

1. What is independent joint control?
2. Why can a coupled robot sometimes be controlled effectively as independent axes?
3. What is the simplified mechanical model of one joint?
4. Why is motor torque approximately proportional to current?
5. What are the position, velocity, and current loops?
6. Why must the inner current loop be faster than the outer loops?
7. What is the physical meaning of proportional gain?
8. What is the physical meaning of derivative gain?
9. How are natural frequency and damping related to $K_p$ and $K_d$?
10. Why can very high gains degrade performance?
11. How does gravity create steady-state error?
12. What is the role of integral action?
13. What is integral windup?
14. What is gravity compensation?
15. How does friction affect joint control?
16. Why does effective joint inertia depend on robot configuration?
17. What is gain scheduling?
18. How does gear ratio affect reflected inertia?
19. Why can mechanical resonance limit control bandwidth?
20. What are the advantages of independent joint control?
21. What are its principal limitations?
22. When would inverse-dynamics control be preferable?

The next section is **5-3. Robot Inverse Dynamics Control**, where we will use the full model

$$
M(q)\ddot q+C(q,\dot q)\dot q+g(q)=\tau
$$

to cancel nonlinear coupling and derive computed-torque control in detail.

## Prompt:
9/26/2026, 3:22:52 AM

next question, in more detail.

## Response:
9/26/2026, 3:22:53 AM

# Section 5-3. Robot Inverse Dynamics Control

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous section, we studied **independent joint control**.

There, we treated each joint approximately as a separate servo axis:

$$
\tau_i
=
K_{p_i}e_i
+
K_{d_i}\dot e_i
$$

That approach is simple and practical, but it does not explicitly compensate for the nonlinear coupling of the robot.

Today we study a more model-based method:

# Inverse Dynamics Control

This method is also commonly called:

- computed-torque control;
- feedback linearization control;
- model-based nonlinear control.

The key idea is:

> Use the robot dynamic model to cancel the nonlinear dynamics, then control the remaining error as if the system were linear.

The robot dynamics are:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
}
$$

If we know $M$, $C$, and $g$, we can choose the control torque so that these nonlinear terms are compensated.

Then the closed-loop system becomes much simpler.

The target error dynamics can be designed as:

$$
\boxed{
\ddot e
+
K_d\dot e
+
K_pe
=
0
}
$$

This is one of the most important ideas in robot control.

---

# 0–5 min — Learning Objectives

By the end of today's lecture, you should understand:

1. why independent joint control has limitations;
2. the basic idea of inverse dynamics;
3. how nonlinear robot dynamics can be cancelled;
4. how computed-torque control is derived;
5. how to choose $K_p$ and $K_d$;
6. the difference between feedforward and feedback linearization;
7. tracking versus regulation;
8. the role of model error;
9. how gravity and Coriolis compensation appear;
10. why inverse dynamics performs well at high speed;
11. its limitations in practical robots.

---

# 5–10 min — Review of Robot Dynamics

Let us begin with the manipulator equation:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
=
\tau
}
$$

For today's derivation, let us initially ignore friction and external forces:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
}
$$

Here:

$$
M(q)
$$

is the inertia matrix,

$$
C(q,\dot q)\dot q
$$

contains Coriolis and centrifugal effects,

and:

$$
g(q)
$$

contains gravity torque.

The important fact is that all these terms depend on robot motion.

So the robot is nonlinear and coupled.

---

# 10–15 min — Why Independent Joint Control Is Limited

Suppose we use only:

$$
\tau=K_pe+K_d\dot e
$$

The actual dynamics remain:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
K_pe+K_d\dot e
$$

The terms $M$, $C$, and $g$ are still present.

Therefore:

- effective inertia changes with posture;
- gravity changes with posture;
- coupling changes with velocity;
- control behavior varies across the workspace.

At low speed this may be acceptable.

At high speed or high accuracy, the nonlinear terms can cause significant tracking error.

Inverse dynamics tries to compensate them directly.

---

# 15–20 min — Core Idea of Inverse Dynamics

Suppose we choose the torque as:

$$
\boxed{
\tau
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
}
$$

where $v$ is a new virtual control input.

Substitute this into the robot dynamics:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
$$

The nonlinear terms cancel:

$$
M(q)\ddot q=M(q)v
$$

Since $M(q)$ is nonsingular:

$$
\boxed{
\ddot q=v
}
$$

This is the key transformation.

The original nonlinear robot becomes, ideally:

$$
\boxed{
\ddot q=v
}
$$

which is a set of decoupled double integrators.

That is why this method is called feedback linearization.

---

# 20–26 min — Choosing the Virtual Input

Now we need to choose $v$.

Define tracking error:

$$
e=q_d-q
$$

Then:

$$
\dot e=\dot q_d-\dot q
$$

and:

$$
\ddot e=\ddot q_d-\ddot q
$$

Choose:

$$
\boxed{
v
=
\ddot q_d
+
K_d\dot e
+
K_pe
}
$$

Because:

$$
\ddot q=v
$$

we get:

$$
\ddot q
=
\ddot q_d
+
K_d\dot e
+
K_pe
$$

Rearrange:

$$
\ddot q_d-\ddot q
+
K_d\dot e
+
K_pe
=
0
$$

Therefore:

$$
\boxed{
\ddot e
+
K_d\dot e
+
K_pe
=
0
}
$$

This is the desired linear error equation.

---

# 26–31 min — Final Computed-Torque Law

Substitute $v$ into the torque equation.

We obtain:

$$
\boxed{
\tau
=
M(q)
\left[
\ddot q_d
+
K_d\dot e
+
K_pe
\right]
+
C(q,\dot q)\dot q
+
g(q)
}
$$

This is the classical computed-torque control law.

Notice the structure.

There are two parts:

$$
\boxed{
\text{Dynamic Compensation}
}
$$

and:

$$
\boxed{
\text{Linear Error Correction}
}
$$

The controller uses the robot model to cancel nonlinear dynamics and then uses PD-like feedback to regulate the remaining error.

---

# 31–36 min — Physical Interpretation

Let us interpret each term.

### Desired acceleration term

$$
M(q)\ddot q_d
$$

provides the torque needed to generate the desired acceleration.

### Velocity-dependent compensation

$$
C(q,\dot q)\dot q
$$

compensates Coriolis and centrifugal effects.

### Gravity compensation

$$
g(q)
$$

supports the robot against gravity.

### Feedback correction

$$
M(q)
\left[
K_d\dot e
+
K_pe
\right]
$$

corrects tracking error.

So the controller is predictive and corrective at the same time.

---

# 36–41 min — Regulation Case

Suppose the desired position is constant:

$$
q_d=\text{constant}
$$

Then:

$$
\dot q_d=0
$$

and:

$$
\ddot q_d=0
$$

The controller becomes:

$$
\boxed{
\tau
=
M(q)
\left[
K_d(-\dot q)
+
K_p(q_d-q)
\right]
+
C(q,\dot q)\dot q
+
g(q)
}
$$

The nonlinear dynamics are compensated, and the robot is driven toward the fixed configuration.

So inverse dynamics works for both:

- regulation;
- trajectory tracking.

---

# 41–47 min — Gain Selection

The ideal error dynamics are:

$$
\ddot e+K_d\dot e+K_pe=0
$$

If $K_p$ and $K_d$ are diagonal, each joint behaves approximately as:

$$
\ddot e_i
+
K_{d_i}\dot e_i
+
K_{p_i}e_i
=
0
$$

Compare with:

$$
\ddot e_i
+
2\zeta_i\omega_{n_i}\dot e_i
+
\omega_{n_i}^2e_i
=
0
$$

Therefore:

$$
\boxed{
K_{p_i}=\omega_{n_i}^2
}
$$

and:

$$
\boxed{
K_{d_i}=2\zeta_i\omega_{n_i}
}
$$

This is elegant because the apparent inertia is cancelled by the model.

So the gains are selected based on desired closed-loop dynamics, not directly on physical joint inertia.

---

# 47–52 min — Numerical Example of Gain Selection

Suppose for one joint we want:

$$
\omega_n=8\text{ rad/s}
$$

and:

$$
\zeta=1
$$

Then:

$$
K_p=\omega_n^2
$$

so:

$$
\boxed{
K_p=64
}
$$

and:

$$
K_d=2\zeta\omega_n
$$

so:

$$
\boxed{
K_d=16
}
$$

The ideal error equation becomes:

$$
\ddot e
+
16\dot e
+
64e
=
0
$$

This gives approximately critically damped response.

---

# 52–57 min — Why Computed Torque Can Outperform Independent Control

In independent control, coupling is treated as disturbance.

In computed torque, coupling is predicted and cancelled.

Suppose joint 2 accelerates rapidly and produces a disturbance torque at joint 1.

Independent control waits until joint 1 moves away from its desired position.

Then feedback corrects it.

Computed torque predicts the coupling through:

$$
M_{12}(q)\ddot q_2
$$

and compensates it before significant error appears.

So:

$$
\boxed{
\text{Independent Control}
=
\text{Reactive Compensation}
}
$$

while:

$$
\boxed{
\text{Inverse Dynamics}
=
\text{Predictive Model Compensation}
}
$$

plus feedback.

---

# 57–63 min — Two-Link Robot Interpretation

For a 2R robot:

$$
\begin{bmatrix}
\tau_1\\
\tau_2
\end{bmatrix}
=
M(q)
\begin{bmatrix}
\ddot q_1\\
\ddot q_2
\end{bmatrix}
+
C(q,\dot q)
\begin{bmatrix}
\dot q_1\\
\dot q_2
\end{bmatrix}
+
g(q)
$$

In independent control, one might use:

$$
\tau_1=K_{p1}e_1+K_{d1}\dot e_1
$$

$$
\tau_2=K_{p2}e_2+K_{d2}\dot e_2
$$

In computed torque:

$$
\tau
=
M(q)
\left[
\ddot q_d+K_d\dot e+K_pe
\right]
+
C(q,\dot q)\dot q
+
g(q)
$$

Now both joints are controlled using the full coupled model.

This is fundamentally a multivariable control approach.

---

# 63–68 min — Feedforward Inverse Dynamics

There is also a simpler model-based method.

Instead of using full feedback linearization, compute nominal feedforward torque:

$$
\boxed{
\tau_{ff}
=
M(q_d)\ddot q_d
+
C(q_d,\dot q_d)\dot q_d
+
g(q_d)
}
$$

Then add PD feedback:

$$
\boxed{
\tau
=
\tau_{ff}
+
K_pe
+
K_d\dot e
}
$$

This is often called inverse-dynamics feedforward plus feedback.

It is not exactly the same as computed torque because the feedback is not multiplied by $M(q)$ in the same way.

But it is easier to implement and still improves tracking greatly.

---

# 68–73 min — Desired-State vs Actual-State Model Evaluation

A practical question is:

Should the dynamic model be evaluated at:

$$
q_d,\dot q_d
$$

or at:

$$
q,\dot q?
$$

For pure feedforward, we often use desired variables:

$$
M(q_d),\quad
C(q_d,\dot q_d),\quad
g(q_d)
$$

For feedback linearization, we typically use actual measured variables:

$$
M(q),\quad
C(q,\dot q),\quad
g(q)
$$

Using actual states improves cancellation of the true current nonlinear dynamics, assuming the model is accurate.

---

# 73–78 min — Model Accuracy

Computed torque assumes the model is known.

In reality, we only have estimates:

$$
\hat M(q)
$$

$$
\hat C(q,\dot q)
$$

$$
\hat g(q)
$$

The implemented controller is therefore:

$$
\boxed{
\tau
=
\hat M(q)v
+
\hat C(q,\dot q)\dot q
+
\hat g(q)
}
$$

If:

$$
\hat M=M,\quad
\hat C=C,\quad
\hat g=g
$$

the cancellation is ideal.

But if not, residual nonlinearities remain.

So inverse dynamics is powerful but model-dependent.

---

# 78–84 min — Effect of Model Error

Let:

$$
\Delta M=M-\hat M
$$

$$
\Delta C=C-\hat C
$$

$$
\Delta g=g-\hat g
$$

Then the actual closed-loop dynamics contain residual terms.

These act like disturbances.

So the real error equation becomes approximately:

$$
\ddot e
+
K_d\dot e
+
K_pe
=
d_{\text{model}}
$$

where:

$$
d_{\text{model}}
$$

contains modeling error.

Feedback gains must be large enough to reject reasonable model uncertainty.

This leads naturally toward robust and adaptive control.

---

# 84–89 min — Payload Uncertainty

One of the most important sources of model error is payload.

Suppose the robot model assumes:

$$
m_p=5\text{ kg}
$$

but the actual payload is:

$$
m_p=10\text{ kg}
$$

Then:

- inertia changes;
- gravity torque changes;
- coupling terms change.

The controller's dynamic compensation becomes inaccurate.

This may cause:

- tracking error;
- overshoot;
- larger feedback effort.

Payload identification or adaptive control can improve performance.

---

# 89–94 min — Friction Compensation

The robot model may be extended:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
=
\tau
$$

Then computed torque becomes:

$$
\boxed{
\tau
=
\hat M(q)v
+
\hat C(q,\dot q)\dot q
+
\hat g(q)
+
\hat\tau_f
}
$$

with a friction estimate such as:

$$
\hat\tau_f
=
B_f\dot q
+
\tau_c\operatorname{sgn}(\dot q)
$$

This can improve low-speed precision.

But friction is difficult to model exactly.

---

# 94–99 min — External Disturbances

Suppose an external force acts at the end effector.

Then:

$$
\tau_{\text{ext}}
=
J^TF_{\text{ext}}
$$

The robot dynamics become:

$$
M\ddot q+C\dot q+g
=
\tau+\tau_{\text{ext}}
$$

or with the sign depending on convention.

If the controller does not know $F_{\text{ext}}$, it appears as a disturbance.

Feedback can reject moderate external disturbances.

For strong physical interaction, however, position tracking alone may not be appropriate.

That leads to force and impedance control.

---

# 99–104 min — Dynamic Decoupling

One major benefit of inverse dynamics is dynamic decoupling.

Originally:

$$
\tau_1
$$

depends on many joint motions,

and:

$$
\tau_2
$$

also depends on many joint motions.

After ideal cancellation:

$$
\ddot q=v
$$

Each joint error follows:

$$
\ddot e_i
+
K_{d_i}\dot e_i
+
K_{p_i}e_i
=
0
$$

So the coupled nonlinear system behaves approximately as independent linear second-order systems.

This is mathematically elegant and practically useful.

---

# 104–109 min — Feedback Linearization

Computed torque is an example of exact feedback linearization.

The general nonlinear system is:

$$
\dot x=f(x)+g(x)u
$$

The control input $u$ is chosen to cancel nonlinear terms and impose simpler linear dynamics.

For robot manipulators, the special mechanical structure makes this particularly natural.

Because $M(q)$ is positive definite and invertible, we can solve for acceleration.

This is one reason manipulators are well suited to model-based nonlinear control.

---

# 109–114 min — Gravity-Only Compensation as Partial Inverse Dynamics

Full inverse dynamics may be computationally or parametrically demanding.

A simpler option is to compensate only gravity:

$$
\boxed{
\tau
=
g(q)
+
K_pe
+
K_d\dot e
}
$$

This is partial model compensation.

Another possibility is:

$$
\tau
=
M(q)\ddot q_d
+
g(q)
+
K_pe
+
K_d\dot e
$$

without explicit Coriolis compensation.

So model-based control can be implemented at different levels of complexity.

The appropriate level depends on performance requirements.

---

# 114–119 min — Computational Requirements

Inverse dynamics requires real-time calculation of:

$$
M(q)
$$

$$
C(q,\dot q)
$$

$$
g(q)
$$

for every control cycle.

For modern processors, this is feasible for many robots.

Efficient methods include:

- recursive Newton–Euler;
- pre-derived symbolic expressions;
- optimized numerical libraries.

Remember from Chapter 3 that recursive Newton–Euler inverse dynamics has approximately linear computational complexity with link number for serial robots.

This makes real-time implementation practical.

---

# 119–124 min — Sensor Requirements

Computed torque requires accurate estimates of:

$$
q
$$

and:

$$
\dot q
$$

Position is usually measured by encoders.

Velocity may be:

- directly measured;
- estimated from encoder signals;
- estimated using an observer.

If velocity estimates are noisy, the Coriolis term and derivative feedback may become noisy.

Therefore, sensor quality strongly affects model-based control performance.

---

# 124–129 min — Acceleration Measurement?

Do we need to measure:

$$
\ddot q
$$

for basic computed-torque control?

No.

The desired acceleration:

$$
\ddot q_d
$$

comes from the trajectory generator.

The controller uses:

$$
q,\quad
\dot q
$$

as measured states.

So direct joint acceleration sensing is generally not required for the standard computed-torque law.

This is an important practical advantage.

---

# 129–134 min — Trajectory Quality Matters

Inverse dynamics depends on:

$$
q_d,\quad
\dot q_d,\quad
\ddot q_d
$$

Therefore, the trajectory should be smooth.

If acceleration has discontinuities, the torque command may also change abruptly.

This can cause:

- vibration;
- current spikes;
- poor tracking.

Therefore, smooth trajectory planning and inverse dynamics work together.

This is one reason quintic or S-curve trajectories are often useful.

---

# 134–139 min — Torque Saturation

Even if the dynamic model says the robot requires:

$$
\tau_i=150\text{ N m}
$$

the actuator may only provide:

$$
\tau_{i,\max}=100\text{ N m}
$$

Then model cancellation fails because the commanded torque cannot be realized.

This can cause large tracking error.

Therefore, trajectory planning must ensure:

$$
|\tau_i(t)|
\le
\tau_{i,\max}
$$

along the planned motion.

Inverse dynamics does not remove physical actuator limits.

---

# 139–144 min — Effect of Sampling and Delay

The theoretical derivation assumes instantaneous continuous feedback.

Real controllers operate digitally.

There is:

- sampling;
- computation time;
- communication delay.

If the model-based compensation is delayed, cancellation becomes imperfect.

At high speed, this can matter significantly.

So real-time implementation requires:

- fast computation;
- deterministic timing;
- appropriate control frequency.

---

# 144–149 min — Lyapunov Interpretation

Let us look at stability more formally.

For ideal computed torque, error dynamics are:

$$
\ddot e+K_d\dot e+K_pe=0
$$

A Lyapunov candidate can be:

$$
\boxed{
V
=
\frac{1}{2}\dot e^T\dot e
+
\frac{1}{2}e^TK_pe
}
$$

Differentiating:

$$
\dot V
=
\dot e^T\ddot e
+
e^TK_p\dot e
$$

Using:

$$
\ddot e
=
-K_d\dot e-K_pe
$$

we get:

$$
\dot V
=
-\dot e^TK_d\dot e
$$

Therefore, if:

$$
K_d>0
$$

then:

$$
\boxed{
\dot V\le0
}
$$

This supports stability of the ideal tracking error dynamics.

---

# 149–154 min — Computed Torque With Integral Action

If constant model error remains, integral action may be added.

For example:

$$
v
=
\ddot q_d
+
K_d\dot e
+
K_pe
+
K_i\int e\,dt
$$

Then:

$$
\tau
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
$$

This can reduce steady-state error due to persistent disturbances.

However, it also introduces:

- possible windup;
- more complex stability analysis.

So integral action should be used carefully.

---

# 154–159 min — Comparison With Independent Joint Control

Let us compare directly.

## Independent joint control

$$
\tau=K_pe+K_d\dot e
$$

Advantages:

- simple;
- robust to moderate modeling error;
- easy to implement.

Disadvantages:

- coupling remains;
- gravity remains unless separately compensated;
- performance varies with posture.

## Computed torque

$$
\tau
=
M(q)
[\ddot q_d+K_d\dot e+K_pe]
+
C(q,\dot q)\dot q
+
g(q)
$$

Advantages:

- compensates coupling;
- compensates gravity;
- better high-speed tracking;
- more uniform closed-loop behavior.

Disadvantages:

- requires a dynamic model;
- sensitive to parameter error;
- more computation.

---

# 159–164 min — High-Gear vs Direct-Drive Robots

Computed torque becomes especially attractive when robot dynamics are strongly coupled.

For a high-reduction industrial robot, local servo loops may already suppress much of the coupling.

For a direct-drive or low-reduction robot, joint coupling is more apparent.

So inverse dynamics can offer larger performance improvement.

Similarly, lightweight collaborative robots with high backdrivability may benefit strongly from model-based control.

---

# 164–169 min — Example: One-Link Computed Torque

Consider:

$$
J\ddot q+g(q)=\tau
$$

Choose:

$$
\tau
=
J
\left[
\ddot q_d
+
K_d\dot e
+
K_pe
\right]
+
g(q)
$$

Substitute:

$$
J\ddot q+g(q)
=
J
\left[
\ddot q_d
+
K_d\dot e
+
K_pe
\right]
+
g(q)
$$

Cancel gravity:

$$
\ddot q
=
\ddot q_d
+
K_d\dot e
+
K_pe
$$

Therefore:

$$
\boxed{
\ddot e
+
K_d\dot e
+
K_pe
=
0
}
$$

This simple example shows the entire method clearly.

---

# 169–174 min — Example With Gravity Model Error

Suppose actual gravity torque is:

$$
g(q)
$$

but controller uses:

$$
\hat g(q)=0.9g(q)
$$

Then residual gravity is approximately:

$$
0.1g(q)
$$

This residual acts as a disturbance.

The feedback terms:

$$
K_pe+K_d\dot e
$$

must compensate it.

Therefore, computed torque does not require perfect modeling to provide benefit.

But performance improves as the model becomes more accurate.

---

# 174–179 min — Parameter Identification

Where do we obtain the robot model?

We need parameters such as:

- link masses;
- center-of-mass locations;
- inertia tensors;
- friction coefficients.

Some come from CAD.

Others can be estimated experimentally.

Robot dynamic identification often uses measured:

$$
q,\quad
\dot q,\quad
\ddot q,\quad
\tau
$$

and solves for unknown dynamic parameters.

A better identified model improves inverse-dynamics control.

---

# 179–184 min — Linear-in-Parameters Property

Many robot dynamics can be written in the form:

$$
\boxed{
\tau
=
Y(q,\dot q,\ddot q)\theta
}
$$

where:

- $Y$: regressor matrix;
- $\theta$: vector of dynamic parameters.

This is important because it separates known motion-dependent quantities from unknown physical parameters.

This structure is especially useful in:

- parameter identification;
- adaptive control.

We will return to this in Section 5-5.

---

# 184–189 min — Disturbance Observer With Inverse Dynamics

A practical high-performance controller may combine:

- inverse dynamics;
- feedback;
- disturbance observer.

For example:

$$
\tau
=
\tau_{\text{model}}
+
\tau_{\text{feedback}}
-
\hat\tau_d
$$

where:

$$
\hat\tau_d
$$

is the estimated disturbance.

This helps compensate:

- friction changes;
- unknown payload;
- external force.

So advanced robot control often combines several ideas rather than relying on a single pure method.

---

# 189–194 min — Cartesian Extension

Inverse dynamics can also be formulated in task space.

Instead of controlling only:

$$
q
$$

we may control:

$$
x
$$

The task-space dynamics can be written conceptually as:

$$
\Lambda(q)\ddot x
+
\mu(q,\dot q)
+
p(q)
=
F
$$

where:

- $\Lambda$: operational-space inertia;
- $\mu$: velocity-dependent term;
- $p$: gravity term.

Then:

$$
\tau=J^TF
$$

maps task-space command into joint torque.

This is called operational-space control and is a natural extension of inverse dynamics.

For this introductory course, it is enough to understand the concept.

---

# 194–199 min — Near Singularities

Task-space inverse dynamics becomes more complicated near kinematic singularities.

Why?

Because the Jacobian loses rank.

Quantities involving:

$$
J^{-1}
$$

or related operational-space matrices can become ill-conditioned.

So even a perfect dynamic model cannot remove kinematic singularity problems.

This again shows the strong connection between:

- kinematics;
- dynamics;
- control.

---

# 199–204 min — Computed Torque and Robustness

A common misconception is that exact cancellation is always desirable.

If the model is inaccurate, aggressive cancellation can sometimes expose sensitivity to model error.

Therefore practical computed-torque systems still need robust feedback.

We can think of the controller as:

$$
\boxed{
\text{Model-Based Compensation}
+
\text{Robust Feedback}
}
$$

The model reduces the burden on feedback.

Feedback handles residual uncertainty.

This is usually a better design philosophy than depending entirely on either one.

---

# 204–209 min — Practical Implementation Sequence

A practical inverse-dynamics controller works approximately as follows:

1. read joint positions $q$;
2. estimate or read $\dot q$;
3. receive $q_d,\dot q_d,\ddot q_d$;
4. calculate tracking errors;
5. evaluate $M(q)$;
6. evaluate $C(q,\dot q)\dot q$;
7. evaluate $g(q)$;
8. compute torque command;
9. apply saturation;
10. send torque/current command to servo drives.

This loop repeats every control cycle.

---

# 209–214 min — Practical Example: Fast Pick-and-Place

Suppose a robot repeatedly moves a 5 kg payload between two stations at high acceleration.

With independent joint control, the shoulder joint may show tracking lag during rapid elbow motion because of coupling.

With computed torque, the model predicts:

- payload inertia;
- inter-joint coupling;
- gravity.

The corresponding feedforward torque is applied before large tracking error develops.

This can improve:

- cycle time;
- path accuracy;
- repeatability under dynamic motion.

---

# 214–219 min — Practical Example: Variable Payload

Now suppose the robot sometimes carries 2 kg and sometimes 10 kg.

If the model is fixed for 2 kg, computed torque becomes inaccurate for the 10 kg payload.

Possible solutions include:

- payload selection in the controller;
- automatic payload identification;
- adaptive control;
- robust control.

This illustrates an important limitation:

$$
\boxed{
\text{Model-based control quality depends strongly on model quality.}
}
$$

---

# 219–224 min — Advantages of Inverse Dynamics Control

Let us summarize its main advantages.

### 1. Explicit compensation of nonlinear dynamics

### 2. Explicit coupling cancellation

### 3. Gravity compensation

### 4. Improved high-speed trajectory tracking

### 5. More uniform closed-loop dynamics over the workspace

### 6. Systematic gain selection

### 7. Strong foundation for advanced control methods

These features make computed torque one of the classical core methods of robot control theory.

---

# 224–229 min — Limitations

Main limitations include:

### 1. Dynamic-model dependence

### 2. Parameter uncertainty

### 3. Friction uncertainty

### 4. Computational burden

### 5. Sensor noise

### 6. Sampling and delay

### 7. Actuator saturation

### 8. Flexible dynamics not captured by rigid-body models

These limitations motivate robust and adaptive methods.

---

# 229–234 min — Common Student Mistakes

Let us review frequent errors.

### Mistake 1: thinking inverse dynamics means inverse kinematics

They are completely different.

Inverse kinematics:

$$
x_d\rightarrow q_d
$$

Inverse dynamics:

$$
q_d,\dot q_d,\ddot q_d
\rightarrow\tau
$$

### Mistake 2: forgetting that $M(q)$ depends on configuration

It is not generally constant.

### Mistake 3: using desired states everywhere without understanding why

Feedback linearization usually evaluates nonlinear compensation using actual state estimates.

### Mistake 4: assuming model cancellation is perfect

Real models are always approximate.

### Mistake 5: ignoring actuator saturation

The calculated torque may exceed hardware limits.

### Mistake 6: forgetting friction and external disturbances

These can create significant residual error.

### Mistake 7: assuming computed torque eliminates the need for feedback

Feedback remains essential.

---

# 234–239 min — Relationship to the Next Sections

Today we assumed the model is known fairly accurately.

But what if:

$$
M,\ C,\ g
$$

are uncertain?

That leads to **robust control**.

What if unknown parameters should be estimated online?

That leads to **adaptive control**.

So the progression is:

$$
\boxed{
\text{Independent Joint Control}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Inverse Dynamics Control}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Robust Control}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Adaptive Control}
}
$$

Each level addresses a new limitation.

---

# 239–245 min — Final Summary

Let us summarize the central derivation.

Robot dynamics:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
}
$$

Choose:

$$
\boxed{
\tau
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
}
$$

Then:

$$
\boxed{
\ddot q=v
}
$$

Choose:

$$
\boxed{
v
=
\ddot q_d
+
K_d\dot e
+
K_pe
}
$$

Therefore:

$$
\boxed{
\ddot e
+
K_d\dot e
+
K_pe
=
0
}
$$

The final computed-torque law is:

$$
\boxed{
\tau
=
M(q)
\left[
\ddot q_d
+
K_d\dot e
+
K_pe
\right]
+
C(q,\dot q)\dot q
+
g(q)
}
$$

This is the main equation to remember.

Its conceptual meaning is:

$$
\boxed{
\text{Cancel nonlinear dynamics}
+
\text{Impose simple linear error dynamics}
}
$$

For review, consider these questions:

1. What is inverse dynamics control?
2. Why is it also called computed-torque control?
3. What nonlinear terms are compensated?
4. What is the virtual control input $v$?
5. How is the error equation derived?
6. Why does the method decouple joint dynamics ideally?
7. How are $K_p$ and $K_d$ chosen?
8. What is the difference between feedforward inverse dynamics and feedback linearization?
9. Why is gravity compensation part of inverse dynamics?
10. Why does computed torque often outperform independent joint control at high speed?
11. What happens when the dynamic model is inaccurate?
12. Why does payload uncertainty matter?
13. Why is feedback still necessary?
14. How does actuator saturation affect model cancellation?
15. Why are smooth desired trajectories important?
16. How can friction compensation be included?
17. What is the linear-in-parameters property?
18. Why is that property useful for adaptive control?
19. What are the main advantages of computed torque?
20. What are its major limitations?

The next section is **5-4. Robust Control**, where we will study how to maintain stability and tracking performance when the robot model is uncertain or external disturbances are present, including sliding-mode ideas, bounded uncertainty, disturbance rejection, and robust compensation.

## Prompt:
9/26/2026, 3:27:17 AM

next question, in more detail.

## Response:
9/26/2026, 3:27:19 AM

# Section 5-4. Robust Control

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous section, we studied **inverse dynamics control**.

The central idea was to use a model of the robot:

$$
M(q)\ddot q+C(q,\dot q)\dot q+g(q)=\tau
$$

and choose the control torque so that the nonlinear dynamics are cancelled.

Ideally, if the model is exact, we can obtain simple linear tracking-error dynamics:

$$
\ddot e+K_d\dot e+K_pe=0
$$

That is a very powerful idea.

However, real robots never have perfectly known models.

The payload may change.

Friction may vary.

Gearbox effects may be uncertain.

External forces may act on the robot.

Link parameters may not be known exactly.

This leads us to today's topic:

# Robust Control

The fundamental question is:

> How can we design a controller that still works well when the robot model is uncertain?

The goal of robust control is not necessarily to identify every unknown parameter exactly.

Instead, we want satisfactory behavior despite uncertainty.

Conceptually:

$$
\boxed{
\text{Nominal Robot}
+
\text{Uncertainty}
+
\text{Disturbance}
\rightarrow
\text{Stable Accurate Control}
}
$$

Today we will study bounded uncertainty, disturbance rejection, robust computed torque, sliding-mode control, boundary layers, chattering, Lyapunov analysis, and practical robust-control considerations.

---

# 0–5 min — Learning Objectives

By the end of today's lecture, you should understand:

1. what robustness means in robot control;
2. the difference between nominal and uncertain models;
3. matched disturbances;
4. bounded uncertainty;
5. robust PD control;
6. robust computed-torque control;
7. sliding surfaces;
8. sliding-mode control;
9. why discontinuous control improves robustness;
10. what chattering is;
11. how boundary-layer methods reduce chattering;
12. how Lyapunov analysis is used;
13. the difference between robust and adaptive control.

---

# 5–11 min — What Does Robust Mean?

Let us start with the meaning of robustness.

Suppose we design a controller using a nominal model.

The nominal robot is:

$$
\hat M(q)\ddot q
+
\hat C(q,\dot q)\dot q
+
\hat g(q)
=
\tau
$$

But the actual robot is:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
+
d(t)
$$

where $d(t)$ represents external disturbance.

The difference between actual and nominal models may be written:

$$
M=\hat M+\Delta M
$$

$$
C=\hat C+\Delta C
$$

$$
g=\hat g+\Delta g
$$

A robust controller should maintain acceptable performance even when:

$$
\Delta M\neq0
$$

$$
\Delta C\neq0
$$

$$
\Delta g\neq0
$$

and:

$$
d(t)\neq0
$$

So robustness means tolerance to uncertainty.

---

# 11–17 min — Sources of Uncertainty in Robots

Where does uncertainty come from?

There are many sources.

### Payload uncertainty

The robot may carry different objects.

### Mass-property uncertainty

CAD data may not exactly match the assembled robot.

### Friction uncertainty

Friction changes with:

- speed;
- temperature;
- lubrication;
- wear.

### Gearbox uncertainty

Backlash and compliance may not be modeled accurately.

### External disturbances

Examples include:

- contact force;
- cable tension;
- unexpected collision;
- vibration.

### Sensor errors

Encoder noise and calibration errors also contribute.

So uncertainty is unavoidable.

The real question is not whether uncertainty exists, but whether the controller can tolerate it.

---

# 17–23 min — Nominal Model Plus Uncertainty

A useful way to write the robot dynamics is:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau+d
}
$$

Suppose our nominal model is:

$$
\hat M,\quad\hat C,\quad\hat g
$$

Then define the lumped uncertainty:

$$
\Delta(q,\dot q,\ddot q)
=
(M-\hat M)\ddot q
+
(C-\hat C)\dot q
+
(g-\hat g)
-d
$$

Then the system can be interpreted as:

$$
\boxed{
\text{Nominal Dynamics}
+
\text{Lumped Uncertainty}
}
$$

This lumping is extremely useful.

Instead of trying to model every uncertainty separately, we treat them as one equivalent disturbance.

---

# 23–29 min — Bounded Uncertainty

Many robust-control methods assume that uncertainty is bounded.

For example:

$$
\boxed{
\|\Delta\|\le\rho
}
$$

where $\rho$ is a known or conservatively estimated bound.

This does not mean we know the exact disturbance.

We only know:

$$
-\rho
\le
\Delta
\le
\rho
$$

in a scalar case.

This distinction is important.

Adaptive control asks:

> What are the unknown parameters?

Robust control often asks:

> How large could the uncertainty become?

Then the controller is designed strong enough to dominate the worst expected uncertainty.

---

# 29–35 min — Why Feedback Alone Provides Some Robustness

Suppose we use simple PD control:

$$
\tau=K_pe+K_d\dot e
$$

An external disturbance creates error.

The feedback controller then produces corrective action.

Therefore ordinary feedback already gives some robustness.

This is one major reason closed-loop control works so well.

But if the uncertainty becomes large, ordinary feedback may require very high gain.

That creates other problems:

- noise amplification;
- vibration;
- actuator saturation.

Robust-control methods try to achieve stronger disturbance rejection in a systematic way.

---

# 35–41 min — Robust Computed-Torque Concept

Recall computed torque:

$$
\tau
=
\hat M(q)v
+
\hat C(q,\dot q)\dot q
+
\hat g(q)
$$

with:

$$
v=
\ddot q_d+K_d\dot e+K_pe
$$

If the model were perfect, the error equation would be:

$$
\ddot e+K_d\dot e+K_pe=0
$$

With model uncertainty, we instead obtain something like:

$$
\boxed{
\ddot e
+
K_d\dot e
+
K_pe
=
w(t)
}
$$

where $w(t)$ represents residual uncertainty.

A robust controller adds another term:

$$
\tau_r
$$

so that:

$$
\boxed{
\tau
=
\tau_{\text{nominal}}
+
\tau_r
}
$$

The purpose of $\tau_r$ is to suppress the uncertainty.

---

# 41–47 min — Sliding-Mode Control: Basic Idea

One of the classical robust-control methods is **sliding-mode control**.

The central idea is to define a variable called a **sliding surface**.

For a scalar tracking problem, define:

$$
\boxed{
s=\dot e+\lambda e
}
$$

where:

$$
\lambda>0
$$

If:

$$
s=0
$$

then:

$$
\dot e+\lambda e=0
$$

whose solution is:

$$
e(t)=e(0)e^{-\lambda t}
$$

Therefore:

$$
e(t)\rightarrow0
$$

So instead of directly forcing both $e$ and $\dot e$ to zero, sliding-mode control first drives:

$$
s\rightarrow0
$$

Then the error automatically converges along the sliding surface.

---

# 47–53 min — Reaching Phase and Sliding Phase

Sliding-mode behavior can be divided into two phases.

### Reaching phase

Initially:

$$
s\neq0
$$

The robust controller drives the state toward:

$$
s=0
$$

### Sliding phase

Once the system reaches:

$$
s=0
$$

it remains near that surface.

Then:

$$
\dot e=-\lambda e
$$

and the tracking error decays.

This gives a simple interpretation:

$$
\boxed{
\text{Reach the surface}
\rightarrow
\text{Slide toward the origin}
}
$$

---

# 53–59 min — Discontinuous Robust Term

A classical sliding-mode robust term is:

$$
\boxed{
u_r=-K\operatorname{sgn}(s)
}
$$

where:

$$
\operatorname{sgn}(s)
=
\begin{cases}
+1,&s>0\\
0,&s=0\\
-1,&s<0
\end{cases}
$$

If $s$ is positive, the control pushes it downward.

If $s$ is negative, the control pushes it upward.

So the control action always points toward:

$$
s=0
$$

The gain $K$ is selected large enough to dominate bounded uncertainty.

---

# 59–65 min — Scalar Example

Suppose a simplified uncertain joint model is:

$$
\ddot q=u+d(t)
$$

where:

$$
|d(t)|\le d_{\max}
$$

Define:

$$
e=q_d-q
$$

and:

$$
s=\dot e+\lambda e
$$

Choose:

$$
u
=
\ddot q_d
+
\lambda\dot e
+
K\operatorname{sgn}(s)
$$

with sign convention chosen consistently.

Then the sliding variable dynamics can be arranged approximately as:

$$
\dot s
=
-d
-
K\operatorname{sgn}(s)
$$

If:

$$
K>d_{\max}
$$

then the robust control term dominates the disturbance.

This drives:

$$
s\rightarrow0
$$

despite uncertainty.

This is the central robustness idea.

---

# 65–71 min — Lyapunov Analysis of Sliding Mode

Let us prove the idea using a simple Lyapunov function:

$$
\boxed{
V=\frac{1}{2}s^2
}
$$

Then:

$$
\dot V=s\dot s
$$

Suppose:

$$
\dot s
=
-d
-
K\operatorname{sgn}(s)
$$

Then:

$$
\dot V
=
-sd
-
K|s|
$$

Since:

$$
|d|\le d_{\max}
$$

we have:

$$
-sd
\le
|s|d_{\max}
$$

Therefore:

$$
\dot V
\le
-(K-d_{\max})|s|
$$

If:

$$
\boxed{
K>d_{\max}
}
$$

then:

$$
\boxed{
\dot V<0
}
$$

for $s\neq0$.

Thus the sliding variable is driven toward zero.

This is a basic robust-stability argument.

---

# 71–77 min — Vector Sliding Surface for a Robot

For an $n$-joint robot, define:

$$
\boxed{
s=\dot e+\Lambda e
}
$$

where:

$$
\Lambda
$$

is a positive-definite matrix, often diagonal.

If:

$$
s=0
$$

then:

$$
\dot e+\Lambda e=0
$$

which gives exponentially decaying tracking error.

A robust controller may take the form:

$$
\boxed{
\tau
=
\tau_{\text{nominal}}
-
K\operatorname{sgn}(s)
}
$$

where the sign function is applied componentwise.

This is the multi-joint extension of sliding-mode control.

---

# 77–83 min — Equivalent Control and Switching Control

Sliding-mode control can be viewed as two parts.

### Equivalent control

This is the smooth model-based component that would maintain:

$$
s=0
$$

under ideal conditions.

### Switching control

This is the robust component:

$$
-K\operatorname{sgn}(s)
$$

that pushes the system toward the surface and rejects bounded uncertainty.

So:

$$
\boxed{
\tau
=
\tau_{\text{eq}}
+
\tau_{\text{sw}}
}
$$

This decomposition is useful conceptually.

---

# 83–89 min — Why Sliding Mode Is Robust

Why is sliding mode so effective against certain uncertainties?

Because once the system is constrained near:

$$
s=0
$$

the switching action repeatedly corrects deviations caused by disturbances.

If the disturbance enters through the same channel as the control input, the controller can directly oppose it.

This type of disturbance is often called a **matched disturbance**.

Matched uncertainty is especially suitable for sliding-mode compensation.

---

# 89–95 min — Matched vs Unmatched Disturbance

Consider:

$$
\dot x=f(x)+g(x)u+g(x)d
$$

The disturbance enters through the same direction $g(x)$ as the control input.

This is matched uncertainty.

Sliding-mode control can strongly reject it.

But suppose disturbance enters through another channel:

$$
\dot x=f(x)+g(x)u+h(x)d
$$

where:

$$
h(x)\neq g(x)
$$

Then the disturbance is unmatched.

It is generally more difficult to reject completely.

This distinction is important in robust-control theory.

---

# 95–101 min — Chattering

The ideal sign function switches instantaneously between:

$$
+K
$$

and:

$$
-K
$$

around:

$$
s=0
$$

In a real digital system, infinitely fast switching is impossible.

Instead, high-frequency oscillation may occur.

This is called:

$$
\boxed{
\text{Chattering}
}
$$

Chattering can cause:

- mechanical vibration;
- actuator wear;
- noise;
- current ripple;
- excitation of unmodeled dynamics.

So although ideal sliding mode is mathematically attractive, practical implementation requires care.

---

# 101–107 min — Boundary-Layer Method

A common method to reduce chattering is to replace the sign function with a saturation function.

Instead of:

$$
\operatorname{sgn}(s)
$$

use:

$$
\boxed{
\operatorname{sat}
\left(
\frac{s}{\phi}
\right)
}
$$

where:

$$
\operatorname{sat}(z)
=
\begin{cases}
1,&z>1\\
z,&|z|\le1\\
-1,&z<-1
\end{cases}
$$

The parameter:

$$
\phi
$$

defines a boundary layer around:

$$
s=0
$$

Inside that layer, control varies continuously instead of switching abruptly.

---

# 107–113 min — Trade-Off of the Boundary Layer

The boundary layer reduces chattering.

But there is a trade-off.

With ideal sign control, theoretically we can enforce:

$$
s=0
$$

very strongly.

With saturation, the system may remain in a small neighborhood:

$$
|s|\le\phi
$$

instead of exactly zero.

So:

$$
\boxed{
\text{Less Chattering}
\leftrightarrow
\text{Small Residual Tracking Error}
}
$$

This is a typical engineering compromise.

---

# 113–119 min — Hyperbolic Tangent Approximation

Another smooth approximation is:

$$
\boxed{
\operatorname{sgn}(s)
\approx
\tanh
\left(
\frac{s}{\phi}
\right)
}
$$

Then:

$$
\tau_r
=
-K
\tanh\left(\frac{s}{\phi}\right)
$$

This produces smooth control effort.

It reduces chattering but again weakens perfect sliding behavior.

In real robot systems, smooth approximations are often more practical than ideal discontinuous control.

---

# 119–125 min — Robust Computed Torque

Let us combine computed torque with sliding-mode robustness.

Define:

$$
s=\dot e+\Lambda e
$$

A nominal model-based torque might be:

$$
\tau_n
=
\hat M(q)
\left[
\ddot q_d+\Lambda\dot e
\right]
+
\hat C(q,\dot q)\dot q
+
\hat g(q)
$$

Then add robust correction:

$$
\boxed{
\tau
=
\tau_n
+
K\operatorname{sgn}(s)
}
$$

with sign convention selected according to the definition of $e$.

The model handles predictable dynamics.

The switching term handles bounded uncertainty.

This is a common robust-control structure.

---

# 125–131 min — Conservative Robust Gain

Suppose uncertainty bound is:

$$
\|\Delta\|\le\rho
$$

Then we may choose:

$$
K>\rho
$$

But what happens if $\rho$ is estimated very conservatively?

Then $K$ becomes unnecessarily large.

Consequences include:

- chattering;
- high actuator effort;
- noise sensitivity.

Therefore, robust design faces an important challenge:

$$
\boxed{
\text{Too small gain}
\rightarrow
\text{insufficient robustness}
}
$$

$$
\boxed{
\text{Too large gain}
\rightarrow
\text{poor practical behavior}
}
$$

---

# 131–137 min — Uncertainty-Dependent Gain

Instead of a constant robust gain, we may use:

$$
K=K(q,\dot q)
$$

based on an estimated uncertainty bound.

For example, if uncertainty grows with velocity, the robust gain may increase at high speed.

Conceptually:

$$
K(q,\dot q)
\ge
\rho(q,\dot q)+\eta
$$

where:

$$
\eta>0
$$

provides a safety margin.

This can reduce unnecessary control effort.

---

# 137–143 min — Robust PD Interpretation

Not every robust controller needs sliding mode.

Suppose uncertainty is relatively small.

We may use:

$$
\tau
=
\hat g(q)
+
K_pe
+
K_d\dot e
$$

with sufficiently strong feedback.

If $K_p$ and $K_d$ are designed with appropriate stability margin, moderate model error can be tolerated.

So robustness is a general property, not a single algorithm.

Sliding-mode control is one important robust-control method, but not the only one.

---

# 143–149 min — Disturbance Observer

Another practical approach is a disturbance observer.

Suppose the nominal model predicts:

$$
\tau_{\text{model}}
$$

From measured motion and applied torque, we estimate disturbance:

$$
\hat d
$$

Then compensate:

$$
\boxed{
\tau
=
\tau_{\text{nominal}}
-
\hat d
}
$$

depending on sign convention.

This can reduce the need for a large discontinuous robust term.

Disturbance observers are widely useful because many uncertainties can be interpreted as equivalent disturbance torque.

---

# 149–155 min — Example: Payload Change

Suppose a robot is modeled with a 2 kg payload.

During operation, it picks up a 6 kg object.

The true gravity torque increases substantially.

An inverse-dynamics controller based on the old payload under-compensates gravity.

Tracking error appears.

A robust controller adds sufficient correction to maintain performance despite this mismatch.

This is a classic example of robustness.

However, if payload variation is very large and persistent, adaptive control may be more efficient than using a permanently large robust gain.

---

# 155–161 min — Example: Unknown Friction

Suppose Coulomb friction is approximately:

$$
\tau_c
$$

but its exact value changes.

Near zero velocity, friction may create significant tracking error.

A robust term can compensate bounded friction uncertainty.

However, if a discontinuous controller is also used near zero velocity, chattering can interact badly with friction.

This is another reason practical implementation usually uses smoothing, observers, or combined compensation methods.

---

# 161–167 min — Robustness to Parameter Errors

Suppose estimated inertia is:

$$
\hat M
$$

and actual inertia is:

$$
M=1.2\hat M
$$

The model has a 20% error.

A pure computed-torque controller will no longer cancel dynamics exactly.

But if feedback and robust compensation are well designed, the robot may still track satisfactorily.

Thus:

$$
\boxed{
\text{Robust controller performance should degrade gracefully as model error increases.}
}
$$

It should not collapse immediately when parameters differ slightly.

---

# 167–173 min — Robustness and Stability Margin

Classical control also discusses robustness in terms of:

- gain margin;
- phase margin.

These indicate how much system gain or phase can change before instability occurs.

Robot robust control often deals with nonlinear uncertainty more directly, but the underlying idea is similar:

$$
\boxed{
\text{How much modeling error can the closed-loop system tolerate?}
}
$$

So robust nonlinear control is connected conceptually to classical stability margins.

---

# 173–179 min — Robustness vs Performance

There is often a trade-off.

A very aggressive robust controller may reject disturbances strongly but generate:

- large torque;
- noise;
- vibration.

A softer controller may produce smoother behavior but larger tracking error.

Therefore controller design balances:

$$
\boxed{
\text{Robustness}
+
\text{Accuracy}
+
\text{Smoothness}
+
\text{Control Effort}
}
$$

There is rarely a single perfect setting.

---

# 179–185 min — Sliding Surface Design

For first-order tracking error, we used:

$$
s=\dot e+\lambda e
$$

For a multi-joint robot:

$$
\boxed{
s=\dot e+\Lambda e
}
$$

where $\Lambda$ may be:

$$
\Lambda
=
\operatorname{diag}
(\lambda_1,\lambda_2,\ldots,\lambda_n)
$$

Larger $\lambda_i$ gives faster error decay once sliding occurs.

But excessively large values demand faster control action.

Thus sliding-surface design also involves performance-versus-effort trade-offs.

---

# 185–191 min — Reference Velocity Interpretation

The sliding surface can be interpreted using a reference velocity.

Define:

$$
\boxed{
\dot q_r
=
\dot q_d+\Lambda e
}
$$

Then:

$$
s
=
\dot q_r-\dot q
$$

depending on the sign convention.

So controlling:

$$
s\rightarrow0
$$

means making the actual joint velocity follow a specially constructed reference velocity.

Different textbooks may define $s$ with opposite signs, but the underlying concept is the same.

---

# 191–197 min — Reference Acceleration

Differentiate:

$$
\dot q_r
=
\dot q_d+\Lambda e
$$

to obtain:

$$
\boxed{
\ddot q_r
=
\ddot q_d+\Lambda\dot e
}
$$

A robust computed-torque controller can then use:

$$
\hat M(q)\ddot q_r
+
\hat C(q,\dot q)\dot q_r
+
\hat g(q)
$$

plus a robust term.

This formulation is common in rigorous nonlinear robot-control derivations.

---

# 197–203 min — Lyapunov Function for Robot Robust Control

For robot manipulators, a common Lyapunov candidate is:

$$
\boxed{
V
=
\frac{1}{2}s^TM(q)s
}
$$

Because:

$$
M(q)
$$

is positive definite,

$$
V>0
$$

for:

$$
s\neq0
$$

Using the structural property:

$$
\dot M-2C
$$

is skew-symmetric, many terms cancel in $\dot V$.

This is one of the reasons robot dynamics have such useful structure for nonlinear control.

The robust term can then be chosen to make:

$$
\dot V<0
$$

despite bounded uncertainty.

---

# 203–209 min — Importance of the Robot Structural Property

Recall from Lagrangian dynamics:

$$
\dot M-2C
$$

can be chosen skew-symmetric.

Therefore:

$$
s^T
\left(
\frac{1}{2}\dot M-C
\right)s
=
0
$$

This dramatically simplifies stability proofs.

It is not an accidental mathematical curiosity.

It is deeply connected to the energy structure of mechanical systems.

This property is used repeatedly in:

- robust control;
- adaptive control;
- passivity-based control.

---

# 209–215 min — Higher-Order Sliding Modes

Classical sliding mode suffers from chattering.

Higher-order sliding-mode methods have been developed to reduce this problem.

One example is super-twisting control.

The details are beyond an introductory course, but the main goal is:

$$
\boxed{
\text{Keep robustness while reducing discontinuous actuator behavior.}
}
$$

For this course, the important point is that practical sliding-mode control has many refinements beyond the ideal sign-function formulation.

---

# 215–221 min — H-Infinity Concept

Another robust-control framework is $H_\infty$ control.

Rather than switching control, it formulates disturbance rejection in terms of system gains.

Conceptually, we design the controller so that:

$$
\boxed{
\frac{\text{Effect of disturbance on controlled output}}
{\text{Magnitude of disturbance}}
}
$$

remains below a specified bound.

The mathematical treatment is more advanced and often uses frequency-domain or state-space optimization.

For introductory robotics, you should recognize $H_\infty$ as another major robust-control family.

---

# 221–227 min — Robust Control in Cartesian Space

Robust control can also be applied to end-effector motion.

Suppose task-space error is:

$$
e_x=x_d-x
$$

Define:

$$
s_x
=
\dot e_x+\Lambda_xe_x
$$

A robust Cartesian force command might include:

$$
F_r
=
-K_x\operatorname{sat}
\left(
\frac{s_x}{\phi}
\right)
$$

Then joint torque is:

$$
\boxed{
\tau
=
J^TF
}
$$

plus compensation terms.

However, kinematic singularities must be considered carefully.

Robust dynamics cannot eliminate geometric singularities.

---

# 227–233 min — Actuator Saturation

Suppose robust theory says we require:

$$
K=120\text{ N m}
$$

but motor limit is:

$$
80\text{ N m}
$$

Then the assumed robustness cannot be achieved.

This is extremely important.

A robustness proof usually assumes the required control input can actually be produced.

Real actuators have limits.

Therefore:

$$
\boxed{
\text{Theoretical robustness}
\neq
\text{physical robustness}
}
$$

unless actuator constraints are included.

---

# 233–239 min — Sampling and Sliding Mode

Ideal sliding-mode theory often assumes continuous-time switching.

A digital controller updates only at:

$$
t_k=kT_s
$$

Therefore, the state oscillates in a small neighborhood around the ideal surface.

Sampling frequency affects:

- chattering;
- tracking accuracy;
- robustness.

This is another reason continuous saturation-type implementations are often preferred in real servo controllers.

---

# 239–245 min — Sensor Noise

Suppose:

$$
s=\dot e+\Lambda e
$$

The derivative term uses velocity measurement.

If:

$$
\dot q
$$

is noisy, then:

$$
s
$$

is noisy.

A high-gain switching term may react strongly to that noise.

Therefore robust control can paradoxically become very sensitive to measurement noise if implemented aggressively.

Filtering helps, but adds delay.

Again we see an engineering trade-off.

---

# 245–251 min — Robust Control vs Adaptive Control

This distinction is very important.

## Robust control

Assume uncertainty is bounded:

$$
\|\Delta\|\le\rho
$$

and design the controller to tolerate it.

The controller may not identify the unknown parameter.

## Adaptive control

Estimate unknown parameters online:

$$
\hat\theta(t)
$$

and update the control law.

So:

$$
\boxed{
\text{Robust Control}
\rightarrow
\text{Tolerate uncertainty}
}
$$

while:

$$
\boxed{
\text{Adaptive Control}
\rightarrow
\text{Learn or estimate uncertainty}
}
$$

These approaches can also be combined.

---

# 251–257 min — When Robust Control Is Appropriate

Robust control is particularly useful when:

- uncertainty bounds are known;
- disturbances are significant;
- exact parameters are difficult to identify;
- rapid disturbance rejection is required;
- safety requires guaranteed stability margins.

Examples may include:

- payload variation;
- uncertain friction;
- external force disturbances;
- field robots operating under variable conditions.

---

# 257–263 min — When Robust Control Can Be Excessive

Robust control is not automatically the best choice.

If uncertainty is small and stable, a simpler controller may perform perfectly well.

Aggressive robust control can add:

- complexity;
- noise sensitivity;
- actuator effort;
- chattering.

Therefore, as engineers, we should always ask:

> How much robustness is actually required?

The simplest controller that reliably meets the requirement may be preferable.

---

# 263–269 min — Practical Robust-Control Architecture

A practical architecture may look like:

$$
\boxed{
\tau
=
\tau_{\text{model}}
+
\tau_{\text{feedback}}
+
\tau_{\text{robust}}
}
$$

where:

$$
\tau_{\text{model}}
$$

handles predictable dynamics,

$$
\tau_{\text{feedback}}
$$

corrects ordinary tracking error,

and:

$$
\tau_{\text{robust}}
$$

handles bounded uncertainty.

This is an excellent general way to think about robust robot control.

---

# 269–275 min — Worked Conceptual Example

Suppose a joint has uncertain disturbance torque satisfying:

$$
|d(t)|\le5\text{ N m}
$$

Define:

$$
s=\dot e+4e
$$

Suppose we choose a robust switching gain:

$$
K=7\text{ N m}
$$

Then:

$$
K>d_{\max}
$$

so there is a robustness margin:

$$
7-5=2\text{ N m}
$$

In the idealized sliding-mode model, this is sufficient to make:

$$
\dot V<0
$$

for nonzero $s$.

If we instead choose:

$$
K=3\text{ N m}
$$

then the disturbance may exceed the robust control authority.

The system may fail to reach the sliding surface.

This shows why uncertainty bounds matter.

---

# 275–281 min — Example With Saturation Function

Instead of:

$$
\tau_r=-7\operatorname{sgn}(s)
$$

we may use:

$$
\tau_r
=
-7
\operatorname{sat}
\left(
\frac{s}{0.05}
\right)
$$

If:

$$
|s|>0.05
$$

the full robust torque is used.

Inside:

$$
|s|\le0.05
$$

the torque varies linearly with $s$.

This reduces chattering.

But it allows a small sliding-variable error.

That is the practical trade-off.

---

# 281–287 min — Common Student Mistakes

Let us review common misunderstandings.

### Mistake 1: thinking robust control means perfect control

It means tolerance to uncertainty, not zero error under all circumstances.

### Mistake 2: using a switching gain smaller than the uncertainty bound

Then robustness cannot be guaranteed.

### Mistake 3: choosing an excessively large switching gain

This can create severe chattering and saturation.

### Mistake 4: ignoring unmatched disturbances

Not all uncertainty can be cancelled by the same control channel.

### Mistake 5: forgetting actuator limits

A proof is meaningless if required torque exceeds motor capacity.

### Mistake 6: ignoring noise and sampling

Real sliding mode differs from the ideal continuous model.

### Mistake 7: confusing robust and adaptive control

Robust control tolerates uncertainty; adaptive control estimates parameters.

---

# 287–293 min — Engineering Interpretation

The most useful engineering interpretation is:

Do not expect your mathematical model to be exact.

Instead, divide the problem into:

$$
\boxed{
\text{Known Dynamics}
}
$$

and:

$$
\boxed{
\text{Unknown but Bounded Effects}
}
$$

Use the model for what you know.

Use feedback and robust compensation for what you do not know.

This is a realistic control philosophy.

---

# 293–300 min — Final Summary and Review Questions

Let us summarize the central ideas.

The uncertain robot may be represented as:

$$
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau+d
$$

A nominal controller uses estimated quantities:

$$
\hat M,\quad\hat C,\quad\hat g
$$

The model error can be lumped into an uncertainty term.

A robust controller may be written:

$$
\boxed{
\tau
=
\tau_{\text{nominal}}
+
\tau_r
}
$$

A classical sliding variable is:

$$
\boxed{
s=\dot e+\Lambda e
}
$$

If:

$$
s=0
$$

then:

$$
\dot e+\Lambda e=0
$$

and the tracking error decays.

A classical robust term is:

$$
\boxed{
\tau_r
=
-K\operatorname{sgn}(s)
}
$$

If uncertainty satisfies:

$$
\|\Delta\|\le\rho
$$

then the robust gain should be selected with sufficient margin over that uncertainty bound.

A simple Lyapunov function is:

$$
\boxed{
V=\frac{1}{2}s^Ts
}
$$

or, for manipulator analysis:

$$
\boxed{
V=\frac{1}{2}s^TM(q)s
}
$$

A saturation approximation:

$$
\boxed{
\operatorname{sat}
\left(
\frac{s}{\phi}
\right)
}
$$

reduces chattering at the cost of small residual error.

The main conceptual distinction is:

$$
\boxed{
\text{Robust Control}
=
\text{Maintain performance despite uncertainty}
}
$$

whereas adaptive control will attempt to estimate unknown parameters online.

Please review the following questions:

1. What does robustness mean in robot control?
2. What are the main sources of uncertainty in a robot?
3. What is the difference between nominal and actual robot dynamics?
4. What is lumped uncertainty?
5. What does it mean for uncertainty to be bounded?
6. Why does ordinary feedback already provide some robustness?
7. What is robust computed torque?
8. What is a sliding surface?
9. Why does $s=0$ imply tracking-error convergence?
10. What are the reaching and sliding phases?
11. What is the purpose of the sign-function control term?
12. How should the switching gain relate to the uncertainty bound?
13. What is matched uncertainty?
14. Why is unmatched uncertainty more difficult?
15. What is chattering?
16. Why can chattering damage practical performance?
17. How does a boundary layer reduce chattering?
18. What is the trade-off introduced by a saturation function?
19. How is Lyapunov analysis used to prove robustness?
20. Why is the skew-symmetry property of robot dynamics useful?
21. What is a disturbance observer?
22. Why must actuator saturation be considered in robust control?
23. How do sampling and sensor noise affect sliding-mode implementation?
24. What is the difference between robust and adaptive control?
25. When is robust control particularly useful?
26. Why is the most aggressive robust controller not always the best engineering solution?

The next section is **5-5. Adaptive Control**, where we will study how a robot can update unknown dynamic parameters online, including the regressor form

$$
\boxed{
\tau=Y(q,\dot q,\ddot q)\theta
}
$$

parameter estimation, adaptation laws, tracking-error-based adaptation, and the distinction between parameter convergence and tracking convergence.

## Prompt:
9/26/2026, 3:31:43 AM

next question, in more detail.

## Response:
9/26/2026, 3:34:08 AM

# Section 5-5. Adaptive Control

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous section, we studied **robust control**. The key idea there was straightforward:

$$
\boxed{
\text{Uncertainty exists, so design the controller to tolerate it.}
}
$$

Today, we take a different approach.

Instead of only tolerating uncertainty, we ask:

> Can the robot estimate important unknown parameters while it is operating, and then use those estimates to improve control?

That is the central idea of:

# Adaptive Control

The basic structure is:

$$
\boxed{
\text{Controller}
+
\text{Parameter Update Law}
}
$$

For robot manipulators, adaptive control is especially attractive because robot dynamics can often be written in the form:

$$
\boxed{
\tau
=
Y(q,\dot q,\ddot q)\theta
}
$$

where:

- $Y$ is a known regressor matrix;
- $\theta$ is a vector containing unknown dynamic parameters.

That structure gives us a systematic way to update the model while the robot is moving.

---

# 0–5 min — Learning Objectives

By the end of this lecture, you should understand:

1. what adaptive control means;
2. why robot dynamics are well suited to adaptation;
3. the difference between unknown states and unknown parameters;
4. the linear-in-parameters representation;
5. the role of the regressor matrix;
6. online parameter estimation;
7. tracking-error-based adaptation;
8. the reference velocity and sliding variable;
9. the structure of a classical adaptive robot controller;
10. Lyapunov-based adaptation;
11. the difference between tracking convergence and parameter convergence;
12. persistent excitation;
13. projection and parameter bounding;
14. practical limitations of adaptive control.

---

# 5–11 min — Why Do We Need Adaptive Control?

Let us begin with a very practical example.

Suppose we design a computed-torque controller assuming the payload mass is:

$$
m_p=5\text{ kg}
$$

But during operation, the robot actually picks up:

$$
m_p=12\text{ kg}
$$

Now several model terms become inaccurate:

- gravity torque;
- inertia;
- coupling effects.

A robust controller may tolerate this mismatch, but if the payload remains different for a long time, it can be more efficient to update the model itself.

That is what adaptive control tries to do.

Conceptually:

$$
\boxed{
\text{Unknown Parameter}
\rightarrow
\text{Observed Tracking Behavior}
\rightarrow
\text{Parameter Update}
}
$$

The updated parameter estimate is then fed back into the controller.

---

# 11–17 min — Robust Control vs Adaptive Control

This distinction is important, so keep it clear.

## Robust control

We assume uncertainty is bounded:

$$
\|\Delta\|\le\rho
$$

and design the controller to tolerate that uncertainty.

The controller does not necessarily learn the true parameter values.

## Adaptive control

We introduce an online estimate:

$$
\hat\theta(t)
$$

and update it during operation.

So the philosophies are:

$$
\boxed{
\text{Robust Control}
\rightarrow
\text{Tolerate uncertainty}
}
$$

$$
\boxed{
\text{Adaptive Control}
\rightarrow
\text{Estimate uncertain parameters}
}
$$

These ideas can also be combined later.

---

# 17–23 min — Unknown State vs Unknown Parameter

A common source of confusion is the difference between a state and a parameter.

Suppose the robot state is:

$$
x=
\begin{bmatrix}
q\\
\dot q
\end{bmatrix}
$$

If $\dot q$ is not measured directly, an observer may estimate it.

That is **state estimation**.

Now suppose the unknown quantity is:

$$
m_2
$$

the mass of link 2.

That is a **parameter**.

Adaptive control mainly deals with unknown or changing parameters such as:

- mass;
- inertia;
- center-of-mass location;
- friction coefficients;
- payload.

So remember:

$$
\boxed{
\text{State changes because the robot moves.}
}
$$

$$
\boxed{
\text{Parameter describes the robot itself.}
}
$$

---

# 23–30 min — Linear-in-Parameters Property

One of the most useful properties of rigid-body robot dynamics is:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
Y(q,\dot q,\ddot q)\theta
}
$$

The dynamics are nonlinear in the joint coordinates, but they can still be linear in a suitable parameter vector.

This point deserves attention.

A robot equation may contain a term such as:

$$
m_2L_1l_{c2}\cos q_2
$$

This is nonlinear in $q_2$, but the physical parameter combination:

$$
m_2L_1l_{c2}
$$

appears linearly.

So we can place that combination into:

$$
\theta
$$

and treat the trigonometric part as part of:

$$
Y
$$

This is the foundation of adaptive robot control.

---

# 30–36 min — Example: Single-Link Robot

Consider a one-link manipulator:

$$
J\ddot q
+
mgl_c\cos q
=
\tau
$$

Assume that $J$ and $mgl_c$ are unknown.

Define:

$$
\theta
=
\begin{bmatrix}
J\\
mgl_c
\end{bmatrix}
$$

Then:

$$
\tau
=
\begin{bmatrix}
\ddot q & \cos q
\end{bmatrix}
\begin{bmatrix}
J\\
mgl_c
\end{bmatrix}
$$

Therefore:

$$
\boxed{
\tau=Y\theta
}
$$

with:

$$
\boxed{
Y=
\begin{bmatrix}
\ddot q & \cos q
\end{bmatrix}
}
$$

This is a simple but very useful example of the regressor idea.

---

# 36–42 min — What Is the Regressor Matrix?

The regressor matrix:

$$
Y
$$

contains quantities that can be calculated from robot motion.

These may include:

$$
q,\quad
\dot q,\quad
\ddot q
$$

The unknown model parameters are stored in:

$$
\theta
$$

So:

$$
\tau=Y\theta
$$

separates the problem neatly into:

$$
\boxed{
\text{Known motion-dependent functions}
}
$$

and:

$$
\boxed{
\text{Unknown physical parameters}
}
$$

That separation is what makes parameter estimation possible.

---

# 42–48 min — Parameter Estimation Concept

Suppose we can measure torque:

$$
\tau
$$

and calculate:

$$
Y
$$

Then ideally:

$$
\tau=Y\theta
$$

If we collect many measurements, we can estimate $\theta$.

For offline identification, write:

$$
\Theta
=
\begin{bmatrix}
Y_1\\
Y_2\\
\vdots\\
Y_N
\end{bmatrix}
$$

and:

$$
T
=
\begin{bmatrix}
\tau_1\\
\tau_2\\
\vdots\\
\tau_N
\end{bmatrix}
$$

Then:

$$
T=\Theta\theta
$$

A least-squares estimate is:

$$
\boxed{
\hat\theta
=
(\Theta^T\Theta)^{-1}
\Theta^TT
}
$$

provided the necessary rank conditions are satisfied.

Adaptive control does something related, but it updates the estimate continuously online.

---

# 48–54 min — Online Adaptation

In adaptive control:

$$
\boxed{
\hat\theta=\hat\theta(t)
}
$$

The estimate changes while the robot operates.

The controller uses:

$$
\hat\theta(t)
$$

in place of the unknown true parameters.

An adaptation law determines:

$$
\dot{\hat\theta}
$$

from tracking behavior.

The structure becomes:

$$
\boxed{
\text{Tracking Error}
\rightarrow
\text{Adaptation Law}
\rightarrow
\hat\theta
\rightarrow
\text{Control Law}
}
$$

So there is an extra feedback loop that updates the controller itself.

---

# 54–60 min — Desired Tracking Variables

Let the desired trajectory be:

$$
q_d(t)
$$

Define tracking error:

$$
\boxed{
e=q_d-q
}
$$

Now define the reference velocity:

$$
\boxed{
\dot q_r
=
\dot q_d+\Lambda e
}
$$

where:

$$
\Lambda>0
$$

Then define:

$$
\boxed{
s=\dot q_r-\dot q
}
$$

Substituting:

$$
s
=
\dot q_d+\Lambda e-\dot q
$$

so:

$$
\boxed{
s=\dot e+\Lambda e
}
$$

This filtered error will become the central variable in the controller.

---

# 60–66 min — Why Use the Filtered Error $s$?

If:

$$
s=0
$$

then:

$$
\dot e+\Lambda e=0
$$

This gives exponentially decaying tracking error:

$$
e(t)\rightarrow0
$$

So instead of controlling position error and velocity error separately, we can focus on driving:

$$
s\rightarrow0
$$

This also gives us a very convenient structure for stability analysis.

---

# 66–72 min — Reference Acceleration

Differentiate the reference velocity:

$$
\dot q_r
=
\dot q_d+\Lambda e
$$

Then:

$$
\boxed{
\ddot q_r
=
\ddot q_d+\Lambda\dot e
}
$$

Now the robot dynamics can be represented using the reference signals:

$$
\boxed{
M(q)\ddot q_r
+
C(q,\dot q)\dot q_r
+
g(q)
=
Y(q,\dot q,\dot q_r,\ddot q_r)\theta
}
$$

This form is extremely useful for adaptive control.

---

# 72–78 min — Classical Adaptive Robot Control Law

A classical adaptive control law can be written as:

$$
\boxed{
\tau
=
Y(q,\dot q,\dot q_r,\ddot q_r)\hat\theta
+
K_Ds
}
$$

with the sign selected consistently with the definition of $s$.

The first term:

$$
Y\hat\theta
$$

is model-based feedforward using estimated parameters.

The second term:

$$
K_Ds
$$

provides feedback stabilization.

Different textbooks may define:

$$
s=\dot q-\dot q_r
$$

instead, in which case the sign of the feedback term changes.

The important point is consistency.

---

# 78–84 min — Parameter Estimation Error

Define:

$$
\boxed{
\tilde\theta=\hat\theta-\theta
}
$$

This is the parameter estimation error.

We cannot directly measure it because the true parameter vector $\theta$ is unknown.

Still, we can design the adaptation law so that tracking remains stable.

The controller only needs measurable or known signals such as:

- $q$;
- $\dot q$;
- $q_d$;
- $\dot q_d$;
- $\ddot q_d$.

---

# 84–90 min — Adaptation Law

A classical gradient-type adaptation law is:

$$
\boxed{
\dot{\hat\theta}
=
\Gamma Y^Ts
}
$$

again with sign chosen consistently with the error convention.

Here:

$$
\Gamma>0
$$

is the adaptation gain matrix.

It determines how quickly the estimated parameters change.

If $\Gamma$ is large:

- adaptation is faster;
- sensitivity to noise increases.

If $\Gamma$ is small:

- estimates change more slowly;
- behavior is smoother.

So adaptation gain must be chosen carefully.

---

# 90–96 min — Lyapunov Function

A standard Lyapunov candidate is:

$$
\boxed{
V
=
\frac{1}{2}s^TM(q)s
+
\frac{1}{2}
\tilde\theta^T
\Gamma^{-1}
\tilde\theta
}
$$

The first term represents tracking-related energy.

The second term represents parameter estimation error.

Because:

$$
M(q)>0
$$

and:

$$
\Gamma^{-1}>0
$$

we have:

$$
V\ge0
$$

This gives us a basis for stability analysis.

---

# 96–102 min — Why the Adaptation Law Has This Particular Form

When we differentiate $V$, cross terms involving:

$$
s^TY\tilde\theta
$$

appear.

The adaptation law is chosen specifically so those terms cancel.

This is one of the elegant features of Lyapunov-based adaptive control.

After cancellation, we can obtain a result of the form:

$$
\boxed{
\dot V=-s^TK_Ds
}
$$

Therefore:

$$
\dot V\le0
$$

if:

$$
K_D>0
$$

This allows us to establish boundedness and tracking convergence under appropriate assumptions.

---

# 102–108 min — Tracking Convergence Does Not Mean Parameter Convergence

This is one of the most important ideas in adaptive control.

Suppose:

$$
s\rightarrow0
$$

and:

$$
e\rightarrow0
$$

Does that imply:

$$
\hat\theta\rightarrow\theta?
$$

Not necessarily.

The robot may track perfectly while some parameter estimates remain incorrect.

Why?

Because a limited trajectory may not contain enough information to distinguish all parameters.

So:

$$
\boxed{
\text{Tracking convergence}
\neq
\text{Parameter convergence}
}
$$

You should remember this distinction.

---

# 108–114 min — Persistent Excitation

For the estimated parameters to converge to their true values, the robot motion must be sufficiently informative.

This idea is captured by **persistent excitation**.

Conceptually, the regressor must contain enough variation over time.

A common mathematical form is:

$$
\boxed{
\int_t^{t+T}
Y^T(\tau)Y(\tau)d\tau
\ge
\alpha I
}
$$

for suitable positive constants $\alpha$ and $T$.

This means the motion excites enough independent dynamic effects to identify the parameters.

---

# 114–120 min — Example of Poor Excitation

Consider again:

$$
\tau
=
J\ddot q
+
mgl_c\cos q
$$

Suppose the robot never accelerates:

$$
\ddot q=0
$$

Then the data contain no information about:

$$
J
$$

The controller may still estimate the gravity-related parameter, but inertia cannot be identified from that motion.

Likewise, if the joint only moves through a tiny angular range, some parameters may be difficult to distinguish.

So parameter identification requires informative motion.

---

# 120–126 min — Excitation Trajectory Design

If parameter identification is important, we can deliberately design trajectories that excite the dynamics.

Such trajectories may include:

- several frequencies;
- different amplitudes;
- coordinated multi-joint motion.

The goal is to make the regressor sufficiently informative and well conditioned.

But the excitation trajectory must still satisfy:

- joint limits;
- speed limits;
- acceleration limits;
- torque limits.

So even parameter identification involves careful trajectory planning.

---

# 126–132 min — Adaptive Control of Unknown Payload

Suppose the main uncertainty is payload mass:

$$
m_p
$$

The controller maintains:

$$
\hat m_p
$$

If the payload is heavier than expected, the gravity compensation becomes insufficient.

Tracking error appears.

The adaptation law adjusts:

$$
\hat m_p
$$

until the model produces a more appropriate control torque.

Conceptually:

$$
\boxed{
\text{Persistent Tracking Error}
\rightarrow
\text{Payload Estimate Adjustment}
}
$$

This is one of the easiest ways to visualize adaptive control.

---

# 132–138 min — Adaptive Control Is Not the Same as Integral Control

These two ideas can look similar because both involve signals evolving over time.

But they are fundamentally different.

Integral control uses:

$$
K_i\int e\,dt
$$

to add corrective control effort.

Adaptive control updates:

$$
\hat\theta(t)
$$

and changes the robot model used by the controller.

So:

$$
\boxed{
\text{Integral Control}
\rightarrow
\text{Accumulate tracking error}
}
$$

$$
\boxed{
\text{Adaptive Control}
\rightarrow
\text{Update model parameters}
}
$$

That distinction matters.

---

# 138–144 min — Parameter Projection

Real adaptive controllers need practical safeguards.

Suppose noise drives a mass estimate to:

$$
\hat m=-3\text{ kg}
$$

That is physically impossible.

A projection method constrains parameter estimates:

$$
\boxed{
\theta_{\min}
\le
\hat\theta
\le
\theta_{\max}
}
$$

For example:

$$
0\le\hat m_p\le20\text{ kg}
$$

This helps keep parameter estimates physically meaningful.

---

# 144–150 min — Dead Zone

Suppose tracking error is already tiny, but sensor noise remains.

If adaptation continues to react to that noise, parameter estimates may drift.

One practical solution is a dead zone.

Adapt only if:

$$
\|s\|>\varepsilon
$$

If:

$$
\|s\|\le\varepsilon
$$

then set:

$$
\dot{\hat\theta}=0
$$

This prevents the adaptation law from reacting unnecessarily to very small errors.

---

# 150–156 min — Sigma Modification

Another practical technique adds leakage:

$$
\boxed{
\dot{\hat\theta}
=
\Gamma Y^Ts
-
\sigma\hat\theta
}
$$

where:

$$
\sigma>0
$$

This tends to prevent parameter drift.

It is commonly referred to as **sigma modification**.

The trade-off is that exact parameter-convergence properties may be altered.

---

# 156–162 min — E-Modification

A related method makes the leakage depend on the tracking error:

$$
\boxed{
\dot{\hat\theta}
=
\Gamma Y^Ts
-
\sigma\|s\|\hat\theta
}
$$

The idea is to preserve stronger adaptation when tracking error is significant while reducing drift when the system is already performing well.

The broader lesson is that practical adaptive control usually modifies the ideal adaptation law to improve robustness.

---

# 162–168 min — Adaptive Control and Noise

Adaptive laws can be quite sensitive to measurement noise.

Suppose:

$$
s=s_{\text{true}}+n
$$

Then:

$$
\dot{\hat\theta}
=
\Gamma Y^Ts
$$

also contains the noise contribution.

If $\Gamma$ is too large, parameter estimates may fluctuate rapidly.

Practical systems may therefore use:

- filtered signals;
- moderate adaptation gains;
- projection;
- dead zones;
- leakage terms.

---

# 168–174 min — Slowly Varying Parameters

Adaptive control works especially well when uncertain parameters are:

- constant;
- unknown;
- or slowly varying.

Examples include:

- payload changes;
- friction variation with temperature;
- tool changes.

If parameters change very rapidly, the adaptation mechanism may not keep up.

In that case, robust control or disturbance observers may be more appropriate.

---

# 174–180 min — Direct and Indirect Adaptive Control

Adaptive control can be divided into two broad approaches.

## Indirect adaptive control

First estimate the model:

$$
\hat\theta
$$

Then use that model to calculate the controller.

So:

$$
\boxed{
\text{Estimate Model}
\rightarrow
\text{Compute Control}
}
$$

## Direct adaptive control

Update controller parameters directly without explicitly identifying every physical parameter.

So:

$$
\boxed{
\text{Tracking Error}
\rightarrow
\text{Controller Parameter Update}
}
$$

Both approaches are important.

---

# 180–186 min — Model Reference Adaptive Control

Another major idea is **model reference adaptive control**, or MRAC.

We define a desired reference model:

$$
\dot x_m=A_mx_m+B_mr
$$

The actual system should behave like this model.

Define:

$$
e=x-x_m
$$

Then controller parameters are adapted so that:

$$
e\rightarrow0
$$

In robotic manipulators, the adaptive control is often formulated directly using mechanical variables, but the underlying model-reference philosophy is closely related.

---

# 186–192 min — Adaptive Computed Torque

A straightforward adaptive version of computed-torque control can be written conceptually as:

$$
\boxed{
\tau
=
\hat M(q)
\left[
\ddot q_d+K_d\dot e+K_pe
\right]
+
\hat C(q,\dot q)\dot q
+
\hat g(q)
}
$$

where the estimated model depends on:

$$
\hat\theta(t)
$$

This is intuitive.

However, rigorous adaptive controllers often use the regressor and filtered error $s$ because that form makes the stability proof cleaner.

---

# 192–198 min — Why Estimate Parameter Combinations?

Robot dynamics may contain combinations such as:

$$
m_2l_{c2}^2+I_2
$$

The joint equations may not allow these physical quantities to be identified separately.

So instead of estimating every physical quantity individually, we often estimate a **base parameter vector**.

This contains only dynamically identifiable combinations.

That is an important concept in robot identification.

---

# 198–204 min — Base Parameter Example

Suppose two physical quantities always appear as:

$$
\theta_1=I+ml_c^2
$$

The dynamics reveal:

$$
\theta_1
$$

but not $I$ and $ml_c^2$ separately.

Trying to estimate both independently can create a poorly conditioned identification problem.

It is better to estimate the combination directly.

---

# 204–210 min — Adaptive Control and Friction

Friction parameters can also be included.

For example:

$$
\tau_f
=
B\dot q
+
\tau_c\operatorname{sgn}(\dot q)
$$

Parameters such as:

$$
B
$$

and:

$$
\tau_c
$$

could be adapted.

However, friction is more difficult because it can include:

- stick-slip;
- Stribeck effect;
- temperature dependence;
- nonsmooth behavior.

So friction adaptation is often more challenging than adapting rigid-body parameters.

---

# 210–216 min — Adaptive Control and External Disturbances

Adaptive control works best for **structured uncertainty** that can be represented through unknown parameters.

An arbitrary disturbance:

$$
d(t)
$$

does not necessarily fit that structure.

For example, an unexpected impact force cannot usually be modeled by slowly changing link mass parameters.

So adaptive control does not replace robust disturbance rejection.

This leads naturally to combined approaches:

$$
\boxed{
\text{Adaptive}
+
\text{Robust}
}
$$

---

# 216–222 min — Robust Adaptive Control

A combined controller may have the form:

$$
\boxed{
\tau
=
Y\hat\theta
+
K_Ds
+
\tau_r
}
$$

where:

- $Y\hat\theta$: adaptive model compensation;
- $K_Ds$: stabilizing feedback;
- $\tau_r$: robust compensation for residual uncertainty.

This division is very useful.

Adaptive control handles structured parameter uncertainty.

Robust control handles unstructured disturbances.

---

# 222–228 min — Example of Parameter Convergence Failure

Suppose the robot remains at one fixed configuration forever.

Then:

$$
q=\text{constant}
$$

$$
\dot q=0
$$

$$
\ddot q=0
$$

The regressor may contain almost no information about inertia parameters.

Tracking can still be perfect.

But:

$$
\hat\theta
$$

may not converge to:

$$
\theta
$$

This is exactly why parameter convergence requires excitation.

---

# 228–234 min — Tracking Convergence Can Still Be Excellent

Even if the parameter estimates are not exact, the controller may produce enough correct torque along the executed trajectory to achieve:

$$
s\rightarrow0
$$

and:

$$
e\rightarrow0
$$

So a controller can succeed as a controller even if it is not a perfect identifier.

That is why we must separate:

$$
\boxed{
\text{Control Objective}
}
$$

from:

$$
\boxed{
\text{Identification Objective}
}
$$

---

# 234–240 min — Adaptation Gain Selection

For a scalar estimate:

$$
\dot{\hat\theta}
=
\gamma Y^Ts
$$

where:

$$
\gamma>0
$$

If $\gamma$ is too small:

- adaptation is slow.

If $\gamma$ is too large:

- estimates become noisy;
- control transients may become aggressive.

So there is no universal best gain.

It depends on:

- noise;
- signal scaling;
- parameter variation rate;
- robot dynamics.

---

# 240–246 min — Parameter Scaling

Suppose one parameter has magnitude:

$$
0.1
$$

and another:

$$
1000
$$

Using the same adaptation gain for both may lead to poor numerical behavior.

A diagonal adaptation matrix:

$$
\Gamma
=
\operatorname{diag}
(\gamma_1,\gamma_2,\ldots,\gamma_p)
$$

allows you to assign different adaptation speeds to different parameters.

Normalization and scaling are often important in practice.

---

# 246–252 min — Sensor Requirements

Adaptive robot control generally requires:

$$
q
$$

and:

$$
\dot q
$$

The desired motion supplies:

$$
q_d,\quad
\dot q_d,\quad
\ddot q_d
$$

The regressor may also use:

$$
\dot q_r,\quad
\ddot q_r
$$

Direct measurement of actual acceleration is often avoided because it tends to be noisy.

This is one advantage of using reference acceleration instead.

---

# 252–258 min — Real-Time Computation

At every control cycle, an adaptive controller may need to:

1. read $q$ and $\dot q$;
2. calculate the tracking error;
3. calculate $s$;
4. construct the regressor $Y$;
5. compute the control torque;
6. update $\hat\theta$;
7. enforce parameter bounds.

Modern processors can usually perform these calculations efficiently.

In practice, model quality and signal quality are often more difficult than raw computation.

---

# 258–264 min — Adaptive Control and Safety

Adaptive systems need supervision.

Suppose noisy data produce an unrealistically large payload estimate.

Then the controller could command excessive torque.

Therefore practical adaptive control should include:

- torque saturation;
- parameter bounds;
- rate limits;
- supervisory logic.

Adaptation must always remain inside the robot's physical and safety limits.

---

# 264–270 min — Example: Adaptive Gravity Compensation

Consider:

$$
J\ddot q+\theta_g\cos q=\tau
$$

where:

$$
\theta_g=mgl_c
$$

is unknown.

For slow motion, assume inertia effects are relatively small.

Use:

$$
\tau
=
\hat\theta_g\cos q
+
K_pe
+
K_d\dot e
$$

If:

$$
\hat\theta_g<\theta_g
$$

gravity is under-compensated.

A tracking error develops.

The adaptation law adjusts:

$$
\hat\theta_g
$$

so that the gravity compensation improves.

This is a very intuitive adaptive-control example.

---

# 270–276 min — Two-Link Robot Interpretation

For a two-link robot, the parameter vector may include combinations involving:

- $m_1$;
- $m_2$;
- $l_{c1}$;
- $l_{c2}$;
- $I_1$;
- $I_2$.

We collect the identifiable combinations into:

$$
\theta
=
\begin{bmatrix}
\theta_1\\
\theta_2\\
\vdots
\end{bmatrix}
$$

and write:

$$
\tau=Y(q,\dot q,\ddot q)\theta
$$

Now both joints contribute information to the parameter-update process.

---

# 276–282 min — Adaptive Control and Dynamic Coupling

A major advantage of model-based adaptation is that it can also update terms associated with dynamic coupling.

Unlike independent joint control, adaptive control can improve estimates related to terms such as:

$$
M_{12}(q)
$$

and other cross-joint effects.

This can improve coordinated motion when the original model is inaccurate.

---

# 282–288 min — Example: Changing Payloads

Imagine a warehouse arm that handles objects ranging from:

$$
1\text{ kg}
$$

to:

$$
10\text{ kg}
$$

A fixed controller may have to use conservative gains.

An adaptive controller can update payload-related model terms when the payload changes.

Potential benefits include:

- improved gravity compensation;
- better acceleration feedforward;
- smaller tracking error;
- reduced dependence on very high feedback gains.

This is one of the most practical motivations for adaptive robot control.

---

# 288–294 min — Common Student Mistakes

Let us review some common mistakes.

### Mistake 1: assuming adaptive control always identifies the true parameters

Not unless the motion provides sufficient excitation.

### Mistake 2: confusing adaptive control with integral control

They update different quantities.

### Mistake 3: using excessively large adaptation gains

This can amplify noise.

### Mistake 4: allowing physically impossible parameter estimates

Use projection or parameter bounds.

### Mistake 5: assuming all uncertainty is parametric

External disturbances may require robust control.

### Mistake 6: confusing tracking convergence with parameter convergence

They are not the same.

### Mistake 7: assuming continuous adaptation is always helpful

Under poor excitation, it can lead to drift.

---

# 294–300 min — Robust, Adaptive, and Combined Control

Let us compare the approaches clearly.

### Robust control

$$
\boxed{
\text{Known uncertainty bound}
\rightarrow
\text{Design to tolerate it}
}
$$

### Adaptive control

$$
\boxed{
\text{Unknown parameters}
\rightarrow
\text{Estimate online}
}
$$

### Robust adaptive control

$$
\boxed{
\text{Estimate structured uncertainty}
+
\text{Reject residual disturbance}
}
$$

Real robots often contain both kinds of uncertainty, so combined approaches can be very useful.

---

# 300–306 min — Relation to Learning-Based Control

Adaptive control should also be distinguished from broader learning-based approaches.

Classical adaptive control usually has:

- an explicit mathematical model;
- explicit adaptation laws;
- formal stability analysis.

Learning-based control may use:

- neural networks;
- reinforcement learning;
- Gaussian processes.

Those methods can approximate more complex unknown dynamics, but classical adaptive control remains valuable because its behavior can often be analyzed rigorously.

---

# 306–312 min — Engineering Design Procedure

If you were developing an adaptive controller for a real robot, a sensible process would be:

1. derive the nominal dynamics;
2. identify uncertain parameters;
3. express the dynamics in regressor form;
4. define the tracking error;
5. construct the reference velocity and acceleration;
6. design the control law;
7. derive the adaptation law;
8. verify stability;
9. add parameter bounds and safety limits;
10. test under representative payload and motion conditions.

This keeps the design systematic.

---

# 312–318 min — Unmodeled Dynamics

Suppose the adaptive controller updates rigid-body parameters very aggressively.

But the real robot has gearbox flexibility.

The adaptation law may try to interpret flexible vibration as an inertia error.

Then the estimated parameters can become misleading.

So the adaptation bandwidth should usually stay below important unmodeled dynamics.

This is a very important practical limitation.

---

# 318–324 min — Parameter Drift

When excitation becomes weak but measurement noise remains, parameter estimates may slowly wander.

This is called:

$$
\boxed{
\text{Parameter drift}
}
$$

Methods used to reduce it include:

- projection;
- dead zones;
- sigma modification;
- resetting;
- freezing adaptation.

Practical adaptive systems often include supervisory logic for exactly this reason.

---

# 324–330 min — When Should Adaptation Be Reduced or Frozen?

Suppose:

$$
\|s\|
$$

is already very small.

The robot is tracking well.

Continuing to adapt based mostly on noise may be harmful.

A practical controller may reduce or stop adaptation when:

$$
\|s\|<\varepsilon
$$

or when excitation is insufficient.

This avoids unnecessary parameter drift.

---

# 330–336 min — When Is Adaptive Control a Good Choice?

Adaptive control is especially useful when:

- uncertain parameters strongly affect robot dynamics;
- parameters change during operation;
- uncertainty has a clear parametric structure;
- sufficient excitation is available;
- high model-based tracking performance is important.

Typical examples include:

- changing payloads;
- uncertain link parameters;
- variable tool mass;
- slowly changing friction.

---

# 336–342 min — When Is It Less Suitable?

Adaptive control may not be necessary when:

- the model is already accurate;
- uncertainty is small;
- ordinary feedback already meets the performance requirement.

It may also be less effective when:

- disturbances change rapidly;
- excitation is poor;
- measurements are very noisy;
- strong unmodeled flexible dynamics dominate.

In those situations, robust control, disturbance observers, or simpler feedback may be preferable.

---

# 342–348 min — Overall Adaptive-Control Architecture

You can summarize the adaptive structure as two interacting loops.

The motion-control loop:

$$
\boxed{
q_d
\rightarrow
\text{Controller}
\rightarrow
\tau
\rightarrow
\text{Robot}
}
$$

And the adaptation loop:

$$
\boxed{
e,\dot e,q,\dot q
\rightarrow
\text{Adaptation Law}
\rightarrow
\hat\theta
\rightarrow
\text{Controller}
}
$$

So the distinctive feature is that the controller itself changes as new information becomes available.

---

# 348–355 min — Final Summary and Review Questions

Let us collect the main equations.

Robot dynamics can often be written:

$$
\boxed{
\tau
=
Y(q,\dot q,\ddot q)\theta
}
$$

The controller maintains an online estimate:

$$
\boxed{
\hat\theta(t)
}
$$

Define:

$$
\boxed{
e=q_d-q
}
$$

and the filtered tracking error:

$$
\boxed{
s=\dot e+\Lambda e
}
$$

with reference velocity:

$$
\boxed{
\dot q_r
=
\dot q_d+\Lambda e
}
$$

and reference acceleration:

$$
\boxed{
\ddot q_r
=
\ddot q_d+\Lambda\dot e
}
$$

A classical adaptive control structure is:

$$
\boxed{
\tau
=
Y(q,\dot q,\dot q_r,\ddot q_r)\hat\theta
+
\text{feedback term}
}
$$

A representative adaptation law is:

$$
\boxed{
\dot{\hat\theta}
=
\Gamma Y^Ts
}
$$

with the sign chosen consistently with the definition of $s$.

A Lyapunov function may be:

$$
\boxed{
V
=
\frac12s^TM(q)s
+
\frac12\tilde\theta^T
\Gamma^{-1}
\tilde\theta
}
$$

The most important conceptual result is:

$$
\boxed{
e(t)\rightarrow0
}
$$

does not automatically imply:

$$
\boxed{
\hat\theta(t)\rightarrow\theta
}
$$

Parameter convergence generally requires sufficiently rich excitation.

For review, consider these questions:

1. What is adaptive robot control?
2. How is adaptive control different from robust control?
3. What is the difference between a state and a parameter?
4. What does linear-in-parameters mean?
5. What is the regressor matrix?
6. Why can nonlinear robot dynamics still be linear in unknown parameters?
7. How can a one-link robot be written in regressor form?
8. What is online parameter adaptation?
9. Why is the filtered error $s=\dot e+\Lambda e$ useful?
10. What is the reference velocity $\dot q_r$?
11. What is the reference acceleration $\ddot q_r$?
12. What is parameter estimation error $\tilde\theta$?
13. What is the role of the adaptation matrix $\Gamma$?
14. Why is Lyapunov analysis useful in adaptive control?
15. Why can tracking converge without parameter convergence?
16. What is persistent excitation?
17. Why is persistent excitation important?
18. What is parameter projection?
19. What is a dead zone?
20. What is sigma modification?
21. What causes parameter drift?
22. What is the difference between direct and indirect adaptive control?
23. Why are base dynamic parameters often estimated instead of every physical parameter?
24. Why is friction adaptation difficult?
25. Why can robust and adaptive control be combined?
26. When is adaptive control especially useful?
27. When might it be unnecessary or ineffective?

The next section is **5-6. Force Control**, where we will move from free-space motion control to physical interaction. We will study contact force regulation, impedance control, admittance control, hybrid position/force control, environment stiffness, force/torque sensing, contact stability, assembly, polishing, and surface-following tasks.

## Prompt:
9/26/2026, 3:36:18 AM

next question, in more detail.

## Response:
9/26/2026, 3:36:18 AM

# Section 5-6. Force Control

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous sections, we mainly considered robots moving in free space.

We controlled:

$$
q(t)
$$

or:

$$
x(t)
$$

so that the robot followed a desired position or trajectory.

But many important robot tasks require **physical contact** with the environment.

Examples include:

- polishing;
- grinding;
- deburring;
- assembly;
- peg-in-hole insertion;
- surface following;
- surgical interaction;
- cooperative manipulation.

In these tasks, position alone is not enough.

We also need to control **interaction force**.

That is the topic of today's lecture:

# Robot Force Control

The central question is:

> How should a robot behave when it physically contacts an environment?

The main control objectives may be:

$$
\boxed{
F\rightarrow F_d
}
$$

or:

$$
\boxed{
x\rightarrow x_d
}
$$

or some combination of both.

Today we will study:

1. why force control is needed;
2. contact mechanics;
3. force sensing;
4. direct force control;
5. impedance control;
6. admittance control;
7. hybrid position/force control;
8. environment stiffness;
9. contact stability;
10. practical industrial examples.

---

# 0–6 min — Why Position Control Alone Is Not Enough

Imagine a robot polishing a metal surface.

Suppose we command the tool tip to move exactly 2 mm into the surface.

If the surface is perfectly known and perfectly rigid, we might predict the contact force.

But in reality:

- surface height may vary;
- the tool may be compliant;
- calibration may be imperfect;
- the workpiece may deform.

Then a small position error can produce a very large contact force.

If environment stiffness is:

$$
K_e
$$

and penetration error is:

$$
\Delta x
$$

then approximately:

$$
\boxed{
F=K_e\Delta x
}
$$

If:

$$
K_e=100{,}000\text{ N/m}
$$

and:

$$
\Delta x=0.001\text{ m}
$$

then:

$$
F=100\text{ N}
$$

A 1 mm position error can create 100 N.

This is why pure stiff position control can be dangerous during contact.

---

# 6–12 min — Free-Space Motion vs Contact Motion

In free space, the main objective is often:

$$
x\rightarrow x_d
$$

There is no large contact force.

During contact, however, position and force become physically related.

If the environment is rigid, the robot may not be free to move in the contact-normal direction.

Instead, the interaction force becomes important.

So a useful distinction is:

$$
\boxed{
\text{Free Space}
\rightarrow
\text{Position Control}
}
$$

$$
\boxed{
\text{Contact}
\rightarrow
\text{Force or Interaction Control}
}
$$

This does not mean position becomes irrelevant.

In many tasks we must control position in some directions and force in others.

---

# 12–18 min — Simple Contact Model

Let us begin with a one-dimensional model.

Suppose the environment surface is located at:

$$
x_e
$$

and behaves like a spring.

Then contact force can be modeled as:

$$
\boxed{
F_e=K_e(x-x_e)
}
$$

for penetration into the environment.

A more realistic model includes damping:

$$
\boxed{
F_e
=
K_e(x-x_e)
+
B_e\dot x
}
$$

where:

- $K_e$: environment stiffness;
- $B_e$: environment damping.

This simple model already explains much of force-control behavior.

---

# 18–24 min — Why Environment Stiffness Matters

Suppose:

$$
K_e
$$

is small.

The environment is soft.

Examples:

- foam;
- rubber;
- soft tissue.

Then a relatively large displacement may create a modest force.

But if:

$$
K_e
$$

is very large, the environment is stiff.

Examples:

- metal fixture;
- machine frame;
- concrete wall.

Then tiny position errors create large force changes.

So force-control difficulty increases with contact stiffness.

This is one reason high-gain position control can become unstable against a stiff environment.

---

# 24–30 min — Force/Torque Sensors

How does the robot know the contact force?

A common solution is a six-axis force/torque sensor mounted near the wrist.

It measures:

$$
\boxed{
w=
\begin{bmatrix}
F_x\\
F_y\\
F_z\\
M_x\\
M_y\\
M_z
\end{bmatrix}
}
$$

This is often called a **wrench**.

The force components are:

$$
F_x,\ F_y,\ F_z
$$

and moment components are:

$$
M_x,\ M_y,\ M_z
$$

The sensor allows direct measurement of robot-environment interaction.

---

# 30–36 min — Other Ways to Estimate Force

A dedicated force sensor is not the only option.

Force may also be estimated from:

- joint torque sensors;
- motor current;
- strain gauges;
- series elastic actuators;
- disturbance observers.

If joint torques are known:

$$
\tau
$$

then Cartesian force can be estimated from:

$$
\boxed{
\tau=J^TF
}
$$

If $J$ has suitable rank, force may be reconstructed approximately using the Jacobian.

However, friction and modeling errors can reduce estimation accuracy.

---

# 36–42 min — Joint Torque and Cartesian Force

Recall from previous sections:

$$
\boxed{
\tau=J^TF
}
$$

This is one of the most important equations in force control.

If we want to generate a desired Cartesian force:

$$
F_d
$$

a simple torque command is:

$$
\boxed{
\tau=J^TF_d
}
$$

possibly combined with compensation for:

- gravity;
- dynamics;
- friction.

This is how end-effector force commands can be converted into joint torques.

---

# 42–49 min — Direct Force Control

Suppose we want contact force:

$$
F\rightarrow F_d
$$

Define force error:

$$
\boxed{
e_F=F_d-F
}
$$

A simple force controller could be:

$$
\boxed{
u_F=K_Fe_F
}
$$

or a PI controller:

$$
\boxed{
u_F
=
K_Pe_F
+
K_I\int e_Fdt
}
$$

The controller adjusts robot motion or torque so that the measured force approaches the desired force.

This is called **direct force control**.

---

# 49–55 min — Why Integral Action Is Common in Force Control

Suppose the robot pushes on a surface with a small force error.

Pure proportional force control may leave:

$$
e_F\neq0
$$

because of static disturbances.

Integral action accumulates the error:

$$
\int e_Fdt
$$

and can reduce steady-state force error.

Therefore PI control is common in direct force regulation.

But excessive integral action can lead to:

- overshoot;
- oscillation;
- windup.

So tuning is important.

---

# 55–61 min — Position-Based Force Control

Force control does not always command torque directly.

Another approach is to modify the commanded position.

Suppose measured force is below desired force:

$$
F<F_d
$$

Then the controller moves slightly further into the surface.

If force is too large, it backs away.

A simple relation might be:

$$
\boxed{
x_c
=
x_d
+
K_F(F_d-F)
}
$$

This is sometimes easier to implement on robots whose low-level interface accepts position commands rather than torque commands.

---

# 61–67 min — Force Control and Contact Direction

Suppose a robot is polishing a flat horizontal surface.

The tool should move along the surface in $x$ and $y$, but maintain a specified normal force in $z$.

So we might want:

$$
x\rightarrow x_d
$$

$$
y\rightarrow y_d
$$

but:

$$
F_z\rightarrow F_{z,d}
$$

This immediately suggests that some directions should use position control, while another direction should use force control.

This leads to hybrid position/force control.

---

# 67–74 min — Hybrid Position/Force Control

The basic idea is:

$$
\boxed{
\text{Position Control in Unconstrained Directions}
}
$$

and:

$$
\boxed{
\text{Force Control in Constrained Directions}
}
$$

Suppose the contact surface constrains motion normal to the surface.

Then we can use a selection matrix:

$$
S
$$

to choose force-controlled directions.

For example, in Cartesian coordinates:

$$
S
=
\begin{bmatrix}
0&0&0\\
0&0&0\\
0&0&1
\end{bmatrix}
$$

might indicate force control in the $z$-direction.

Then:

$$
I-S
$$

selects the position-controlled directions.

---

# 74–80 min — Hybrid Control Structure

Conceptually, a hybrid controller can be written as:

$$
\boxed{
F_c
=
(I-S)F_{\text{position}}
+
S F_{\text{force}}
}
$$

Then joint torque is:

$$
\boxed{
\tau=J^TF_c
}
$$

This allows the robot to:

- follow a path tangentially;
- regulate force normally.

This is very useful in:

- polishing;
- grinding;
- surface tracking;
- assembly.

---

# 80–86 min — Example: Surface Polishing

Suppose the robot tool moves along:

$$
x_d(t),\ y_d(t)
$$

while desired normal force is:

$$
F_{z,d}=30\text{ N}
$$

The position controller determines tangential motion.

The force controller adjusts the normal direction to maintain:

$$
F_z\approx30\text{ N}
$$

If surface height changes slightly, the robot automatically moves up or down.

This is much better than commanding a fixed $z$-position.

---

# 86–92 min — Limitation of Pure Hybrid Force/Position Control

Hybrid force/position control works well when the contact geometry is known.

But it assumes we know clearly which directions are constrained and which are free.

In complicated contact:

- contact normals may change;
- friction may couple directions;
- surfaces may deform.

Another approach is to control the robot's apparent mechanical behavior.

This is called **impedance control**.

---

# 92–99 min — Impedance Control

Impedance control does not directly command only force or only position.

Instead, it specifies a desired relationship between force and motion.

A typical desired behavior is:

$$
\boxed{
M_d\ddot e
+
D_d\dot e
+
K_de
=
F_{\text{ext}}
}
$$

where:

- $M_d$: desired apparent inertia;
- $D_d$: desired damping;
- $K_d$: desired stiffness.

The robot is made to behave like a virtual mechanical impedance.

In simple terms:

$$
\boxed{
\text{External Force}
\rightarrow
\text{Controlled Motion Response}
}
$$

---

# 99–105 min — Physical Meaning of Impedance

Imagine pushing the robot end effector with your hand.

If:

$$
K_d
$$

is very large, the robot feels stiff.

If:

$$
K_d
$$

is small, the robot yields more easily.

If:

$$
D_d
$$

is large, motion feels heavily damped.

If:

$$
M_d
$$

is large, the robot feels heavy.

Therefore, impedance control allows us to design how the robot physically "feels" during interaction.

This is extremely important for collaborative robots.

---

# 105–111 min — Desired Impedance in One Dimension

Suppose:

$$
e=x_d-x
$$

and we want:

$$
\boxed{
M_d\ddot e
+
D_d\dot e
+
K_de
=
-F_{\text{ext}}
}
$$

depending on sign convention.

If the environment pushes the robot, the robot yields according to the chosen virtual mass-spring-damper behavior.

At static equilibrium:

$$
\dot e=0
$$

$$
\ddot e=0
$$

so:

$$
K_de=F_{\text{ext}}
$$

Therefore:

$$
\boxed{
e=\frac{F_{\text{ext}}}{K_d}
}
$$

This gives a very intuitive relationship between stiffness and displacement.

---

# 111–117 min — Stiff vs Compliant Robot Behavior

Suppose:

$$
K_d=10{,}000\text{ N/m}
$$

and external force is:

$$
F=100\text{ N}
$$

Then:

$$
e=0.01\text{ m}
$$

or 10 mm.

If instead:

$$
K_d=100{,}000\text{ N/m}
$$

then:

$$
e=0.001\text{ m}
$$

or 1 mm.

So larger stiffness means less motion for the same force.

This is the mechanical interpretation of impedance control.

---

# 117–123 min — Admittance Control

Admittance control is closely related but implemented differently.

In impedance control, we often think:

$$
\boxed{
\text{Motion Error}
\rightarrow
\text{Force Command}
}
$$

In admittance control:

$$
\boxed{
\text{Measured Force}
\rightarrow
\text{Motion Command}
}
$$

A desired admittance model may be:

$$
\boxed{
M_d\ddot x_c
+
D_d\dot x_c
+
K_d(x_c-x_0)
=
F_{\text{ext}}
}
$$

We measure the external force and calculate a compliant motion command.

---

# 123–129 min — Impedance vs Admittance

A useful practical distinction is:

### Impedance control

Often natural for torque-controlled or highly backdrivable robots.

### Admittance control

Often natural for stiff position-controlled robots with a force sensor.

A stiff industrial robot may not accept direct torque control.

But it may accept a Cartesian position command.

Then force is measured and converted into a position correction.

That is effectively admittance behavior.

---

# 129–135 min — Example of Admittance Control

Suppose a human pushes a collaborative robot with:

$$
F_h=20\text{ N}
$$

An admittance controller may generate desired velocity:

$$
\dot x_d
=
K_AF_h
$$

If:

$$
K_A=0.01\frac{\text{m/s}}{\text{N}}
$$

then:

$$
\dot x_d=0.2\text{ m/s}
$$

The harder the human pushes, the faster the robot moves.

A more sophisticated controller includes inertia and damping to create more natural behavior.

---

# 135–141 min — Contact Stability

Force control can become unstable.

Why?

Because the robot controller, mechanical structure, sensor, and environment form one closed-loop dynamic system.

Important factors include:

- environment stiffness;
- controller gain;
- sampling delay;
- sensor noise;
- robot stiffness.

A controller stable in free space may become unstable in hard contact.

This is one of the most important practical lessons in force control.

---

# 141–147 min — Why Stiff Environments Are Difficult

Consider:

$$
F_e=K_ex
$$

If $K_e$ is extremely large, a tiny movement changes force rapidly.

A high-gain force controller can then overcorrect.

For example:

1. force is slightly low;
2. robot moves inward;
3. force jumps too high;
4. robot moves outward;
5. force becomes too low again.

This can produce oscillation.

Therefore force-loop bandwidth must be chosen carefully.

---

# 147–153 min — Robot Compliance and Environment Compliance

The effective contact stiffness depends on both robot and environment.

If robot stiffness is:

$$
K_r
$$

and environment stiffness is:

$$
K_e
$$

then for two compliant elements in series:

$$
\boxed{
\frac{1}{K_{\text{eq}}}
=
\frac{1}{K_r}
+
\frac{1}{K_e}
}
$$

or:

$$
\boxed{
K_{\text{eq}}
=
\frac{K_rK_e}{K_r+K_e}
}
$$

This equivalent stiffness strongly affects interaction dynamics.

---

# 153–159 min — Passive Compliance

Force control does not have to be purely active.

Mechanical compliance can be built into the robot.

Examples include:

- springs;
- flexible wrists;
- series elastic actuators;
- remote-center-compliance devices.

Passive compliance has advantages:

- very fast physical response;
- no computation delay;
- improved contact tolerance.

Active control can then work together with mechanical compliance.

---

# 159–165 min — Series Elastic Actuation

A series elastic actuator places a spring between the motor and load.

If spring stiffness is:

$$
K_s
$$

and spring deflection is:

$$
\Delta x
$$

then force is approximately:

$$
\boxed{
F=K_s\Delta x
}
$$

This allows force to be estimated from spring deflection.

Benefits include:

- force sensing;
- shock tolerance;
- safer interaction.

The trade-off is reduced mechanical stiffness and bandwidth.

---

# 165–171 min — Force Sensor Calibration and Bias

Force sensors are not perfect.

They may have:

- bias;
- drift;
- cross-axis sensitivity;
- noise.

Before contact, the sensor is often zeroed.

But the tool itself has weight.

So measured force must often be compensated for:

- tool mass;
- gravity;
- orientation.

Otherwise, the sensor may report apparent contact force even in free space.

---

# 171–177 min — Gravity Compensation in Force Sensing

Suppose a tool of mass $m_t$ is attached to the wrist.

Gravity force in world coordinates is:

$$
F_g=
\begin{bmatrix}
0\\
0\\
-m_tg
\end{bmatrix}
$$

The sensor frame rotates with the wrist.

Therefore gravity must be transformed into the sensor frame before subtraction.

This is a practical application of the rotation matrices we studied in Chapter 3.

Without proper gravity compensation, force control can be inaccurate.

---

# 177–183 min — Force Filtering

Force measurements often contain noise.

A low-pass filter may be used:

$$
F_f(s)
=
\frac{\omega_c}{s+\omega_c}F(s)
$$

But filtering introduces delay.

This creates the familiar trade-off:

$$
\boxed{
\text{More Filtering}
\rightarrow
\text{Less Noise}
+
\text{More Delay}
}
$$

In force control, too much delay can reduce contact stability.

So force filtering must be designed carefully.

---

# 183–189 min — Contact Detection

Before regulating force, the robot must often detect when contact begins.

A simple method is:

$$
\boxed{
|F|>F_{\text{th}}
}
$$

where $F_{\text{th}}$ is a threshold.

The control sequence may be:

1. approach under position control;
2. detect contact;
3. switch to force or impedance control.

However, sudden switching can cause transients.

Smooth transition is preferable.

---

# 189–195 min — Approach Phase and Contact Phase

A typical contact task therefore has several phases.

### Phase 1 — Free-space approach

Use position control.

### Phase 2 — Contact detection

Monitor force.

### Phase 3 — Force buildup

Increase force gradually.

### Phase 4 — Contact task

Maintain desired force while moving.

### Phase 5 — Release

Reduce force and leave the surface.

This staged structure is common in industrial force-control applications.

---

# 195–201 min — Force Ramping

Suppose desired contact force is:

$$
F_d=100\text{ N}
$$

It may be undesirable to command 100 N instantly.

Instead, ramp it:

$$
F_d(t)
=
\begin{cases}
\frac{100}{T_r}t,&0\le t<T_r\\
100,&t\ge T_r
\end{cases}
$$

This reduces impact and control transients.

Smooth force trajectories are just as important as smooth position trajectories.

---

# 201–207 min — Peg-in-Hole Assembly

Consider peg-in-hole insertion.

If the peg is slightly misaligned, pure position control may create large lateral forces and jamming.

Force-sensitive control can detect contact with the hole edge.

Compliant or impedance behavior allows the peg to reposition slightly.

This is one of the classic applications of force control.

The goal is not simply:

$$
x=x_d
$$

but rather controlled interaction during uncertain contact.

---

# 207–213 min — Remote Center Compliance

A mechanical device known as remote center compliance can help peg-in-hole insertion.

It allows small translations and rotations so contact forces naturally guide the peg toward alignment.

This is an example of combining:

$$
\boxed{
\text{Mechanical Compliance}
+
\text{Active Robot Control}
}
$$

Good robot design often uses both instead of relying entirely on software.

---

# 213–219 min — Grinding and Polishing

In grinding or polishing, desired force may be approximately constant:

$$
F_n=F_d
$$

while tangential tool velocity follows the process path.

If force is too small:

- material removal may be insufficient.

If force is too large:

- tool wear increases;
- surface damage may occur.

So maintaining force is directly related to process quality.

---

# 219–225 min — Surface Following

Suppose the surface profile is not known exactly.

The robot commands tangential path motion but adjusts normal position from force feedback.

Then:

$$
x_t(t)
$$

comes from the path planner,

while:

$$
x_n(t)
$$

is corrected by the force controller.

This lets the robot follow an imperfect or curved surface automatically.

---

# 225–231 min — Force Control in Assembly

Assembly tasks often require very small forces.

Examples include:

- connector insertion;
- bearing fitting;
- delicate component placement.

Force control can be used to detect:

- first contact;
- misalignment;
- insertion completion.

The force signal therefore acts both as:

- a control variable;
- a source of task information.

---

# 231–237 min — Hybrid Position/Force Example in 3D

Suppose the robot moves a tool over a vertical wall.

The wall normal is the $x$-direction.

We may choose:

$$
F_x\rightarrow F_{x,d}
$$

while controlling:

$$
y\rightarrow y_d
$$

$$
z\rightarrow z_d
$$

and perhaps tool orientation.

The selection matrix may be:

$$
S=
\begin{bmatrix}
1&0&0\\
0&0&0\\
0&0&0
\end{bmatrix}
$$

for translational force control in $x$.

This is the simplest picture of hybrid control.

---

# 237–243 min — Six-Dimensional Hybrid Control

For a full Cartesian wrench:

$$
w=
\begin{bmatrix}
F_x\\F_y\\F_z\\M_x\\M_y\\M_z
\end{bmatrix}
$$

the selection matrix is:

$$
S\in\mathbb{R}^{6\times6}
$$

For example, we may control:

- three positions;
- two orientations;
- one contact force.

The matrix $S$ selects the force-controlled components.

This gives a general six-dimensional framework.

---

# 243–249 min — Constraint Frames

Force-controlled directions should often be expressed in a frame aligned with the contact surface.

For example:

- $z_c$: surface normal;
- $x_c,y_c$: tangential directions.

Then the control law becomes intuitive:

$$
F_{z_c}\rightarrow F_d
$$

while:

$$
x_c,y_c
$$

are position-controlled.

This means coordinate-frame design is essential in force control.

---

# 249–255 min — Friction at Contact

Real contact includes friction.

A simple Coulomb model is:

$$
\boxed{
|F_t|\le\mu F_n
}
$$

where:

- $F_t$: tangential force;
- $F_n$: normal force;
- $\mu$: friction coefficient.

If:

$$
|F_t|<\mu F_n
$$

contact may stick.

If the limit is exceeded, sliding occurs.

This complicates hybrid force control because normal and tangential interaction are no longer completely independent.

---

# 255–261 min — Contact Constraints

For a rigid surface, the robot may be constrained by:

$$
\phi(x)=0
$$

where $\phi(x)$ describes the surface.

Differentiating:

$$
\nabla\phi(x)^T\dot x=0
$$

for motion tangent to the surface.

The surface normal is related to:

$$
\nabla\phi(x)
$$

This gives a mathematical description of constrained motion.

The normal direction is naturally associated with force control.

---

# 261–267 min — Force Control and Jacobian Transpose

Suppose we calculate a Cartesian wrench command:

$$
F_c
$$

Joint torques are:

$$
\boxed{
\tau=J^TF_c
}
$$

If gravity compensation is included:

$$
\boxed{
\tau
=
J^TF_c+g(q)
}
$$

For dynamic motion, we may also include:

$$
M(q)\ddot q
$$

and:

$$
C(q,\dot q)\dot q
$$

This demonstrates how force control builds directly on the kinematics and dynamics studied earlier.

---

# 267–273 min — Operational-Space Dynamics

For advanced control, robot dynamics can be expressed in Cartesian space:

$$
\boxed{
\Lambda(q)\ddot x
+
\mu(q,\dot q)
+
p(q)
=
F
}
$$

where:

- $\Lambda(q)$: operational-space inertia;
- $\mu$: Coriolis/centrifugal term;
- $p$: gravity term.

This provides a natural framework for task-space force and impedance control.

The full derivation is beyond the introductory level, but the idea is important.

---

# 273–279 min — Force Control and Singularities

Force control is also affected by kinematic singularities.

Recall:

$$
\tau=J^TF
$$

Near singularity, force and velocity transmission become highly directional.

Some Cartesian force directions may become difficult to control accurately.

Therefore, contact trajectories should avoid poorly conditioned configurations when possible.

Singularity analysis remains important even in force-control tasks.

---

# 279–285 min — Passivity Concept

Interaction stability is often analyzed using the concept of **passivity**.

A passive system does not generate unlimited energy on its own.

Mechanical elements such as:

- mass;
- spring;
- damper

are naturally associated with passive behavior.

Impedance control is attractive partly because it can be designed with physically meaningful energy properties.

Passivity is especially important in:

- teleoperation;
- human-robot interaction;
- uncertain contact environments.

---

# 285–291 min — Energy Interpretation of Contact

Suppose the virtual spring energy is:

$$
V_s=\frac{1}{2}e^TK_de
$$

The damping term dissipates energy:

$$
P_d=-\dot e^TD_d\dot e
$$

A well-designed impedance controller can therefore be interpreted as storing and dissipating energy in a controlled way.

This gives useful intuition for contact stability.

---

# 291–297 min — Force Control and Human Interaction

Consider a collaborative robot.

If a person pushes the robot, we may want it to yield safely.

High-stiffness position control would resist strongly.

Impedance or admittance control can produce compliant behavior.

For example:

$$
M_d\ddot x
+
D_d\dot x
=
F_h
$$

The human force determines robot acceleration and velocity.

This is useful for:

- hand-guiding;
- collaborative assembly;
- rehabilitation robots.

---

# 297–303 min — Admittance for Hand Guiding

Suppose we choose:

$$
M_d=5\text{ kg}
$$

$$
D_d=50\text{ N s/m}
$$

and no virtual spring.

Then:

$$
5\ddot x+50\dot x=F_h
$$

If the operator pushes, the robot begins to move.

When the operator stops pushing, damping slows the robot.

This creates an intuitive hand-guiding behavior.

---

# 303–309 min — Force Control Bandwidth

Force-control bandwidth is usually limited by:

- sensor bandwidth;
- actuator bandwidth;
- structural resonance;
- environment stiffness;
- sampling delay.

Trying to make force control arbitrarily fast can lead to instability.

So the controller must be tuned with the full contact dynamics in mind.

This is another case where higher gain is not always better.

---

# 309–315 min — Soft vs Hard Contact

Force-control behavior differs between:

### Soft contact

Low stiffness:

$$
K_e\text{ small}
$$

The robot can move relatively far while force changes gradually.

### Hard contact

High stiffness:

$$
K_e\text{ large}
$$

Very small motion creates large force changes.

Hard contact generally demands more conservative control gains and better sensing.

---

# 315–321 min — Switching Between Position and Force Control

Suppose the robot approaches a surface.

Before contact:

$$
F\approx0
$$

So position control is appropriate.

After contact:

$$
F>F_{\text{th}}
$$

we switch to force control.

But abrupt mode switching may produce discontinuities.

A smoother approach is to blend controllers over a short transition interval.

For example:

$$
u
=
(1-\alpha)u_p+\alpha u_f
$$

with:

$$
0\le\alpha\le1
$$

changing gradually.

---

# 321–327 min — Contact Loss

Force control also needs to handle loss of contact.

Suppose the robot is following a surface and suddenly reaches an edge.

Then:

$$
F\rightarrow0
$$

A pure force controller may continue moving aggressively toward the missing surface.

Therefore, contact-state logic must detect:

$$
F<F_{\text{release}}
$$

and switch back to an appropriate free-space mode.

This is an important practical safeguard.

---

# 327–333 min — Force Limits

Even when desired force is moderate, software should enforce:

$$
|F|\le F_{\max}
$$

and:

$$
|M|\le M_{\max}
$$

If these limits are exceeded, the robot may:

- reduce motion;
- retract;
- stop.

Force limiting is therefore both a control and safety function.

---

# 333–339 min — Sensor Saturation

Force sensors themselves have measurement limits.

If actual load exceeds sensor range, output may saturate.

Then the controller no longer has reliable force information.

Therefore sensor range must be selected according to:

- expected process force;
- overload conditions;
- tool weight.

Good force-control design begins with appropriate sensing hardware.

---

# 339–345 min — Tool Transformation

A force/torque sensor may not be located at the actual contact point.

Suppose the sensor is at the wrist and the contact point is displaced by vector:

$$
r
$$

Then force creates an additional moment:

$$
\boxed{
M=r\times F
}
$$

Therefore wrench transformation is required between:

- sensor frame;
- tool frame;
- contact frame.

This is another application of rigid-body transformations.

---

# 345–351 min — Wrench Transformation Concept

If the coordinate frame changes, both force and moment must be transformed.

A wrench transformation is related to the dual of the velocity transformation.

You do not need the full derivation today, but remember:

$$
\boxed{
\text{Force control requires correct coordinate-frame transformation just as motion control does.}
}
$$

A force command in the wrong frame can produce incorrect robot behavior.

---

# 351–357 min — Practical Design of a Polishing Controller

Suppose we are designing a polishing task.

A reasonable high-level control strategy could be:

1. plan tangential tool path;
2. approach surface under position control;
3. detect first contact;
4. ramp normal force to desired value;
5. maintain normal force with force or admittance control;
6. continue tangential path;
7. monitor force limits;
8. ramp force down;
9. retract.

This sequence combines planning, sensing, force control, and safety.

---

# 357–363 min — Practical Design of Peg-In-Hole Control

For peg insertion:

1. move above hole;
2. approach slowly;
3. detect contact;
4. lower vertical stiffness;
5. use lateral compliance;
6. detect insertion from force pattern;
7. continue until depth condition is satisfied.

A common strategy is high stiffness in insertion direction but lower stiffness laterally, or vice versa depending on the task geometry.

This demonstrates that impedance can be directional.

---

# 363–369 min — Anisotropic Impedance

The desired stiffness matrix can be:

$$
\boxed{
K_d=
\begin{bmatrix}
K_x&0&0\\
0&K_y&0\\
0&0&K_z
\end{bmatrix}
}
$$

We can choose:

$$
K_x\neq K_y\neq K_z
$$

For example:

- low stiffness laterally;
- high stiffness along an insertion direction.

This allows the robot to yield in selected directions while remaining precise in others.

---

# 369–375 min — Rotational Impedance

Impedance control can also regulate orientation.

Let orientation error be represented by:

$$
e_R
$$

and angular velocity error:

$$
e_\omega
$$

Then a rotational moment command may be:

$$
\boxed{
M_c
=
K_Re_R
+
D_Re_\omega
}
$$

This creates virtual rotational stiffness and damping.

So full Cartesian impedance can include both:

- translation;
- rotation.

---

# 375–381 min — Six-Dimensional Impedance

A general wrench command may be written:

$$
\boxed{
W_c
=
K e
+
D\dot e
}
$$

where:

$$
e\in\mathbb{R}^6
$$

contains translational and rotational pose error.

Then:

$$
\tau=J^TW_c
$$

plus dynamic compensation.

This is the conceptual basis of many modern collaborative robot controllers.

---

# 381–387 min — Force Control Without a Force Sensor

Can we do force control without a wrist force sensor?

Sometimes.

If the robot has accurate joint torque sensors, estimate:

$$
\tau_{\text{ext}}
=
\tau_{\text{measured}}
-
\tau_{\text{model}}
$$

Then:

$$
F_{\text{ext}}
\approx
J^{\dagger T}
\tau_{\text{ext}}
$$

in an appropriate formulation.

However, estimation quality depends on:

- friction model;
- dynamic model;
- sensor accuracy.

Direct force sensing is generally more reliable for precise contact force measurement.

---

# 387–393 min — Collision Detection

The same external torque estimation can also be used for collision detection.

If:

$$
\|\tau_{\text{ext}}\|>\tau_{\text{threshold}}
$$

the controller may infer unexpected contact.

Then it can:

- stop;
- reduce force;
- enter compliant mode.

This connects force sensing to robot safety.

---

# 393–399 min — Force Control and Uncertainty

The environment itself may be uncertain.

We may not know:

$$
K_e
$$

accurately.

The contact location may also be uncertain.

Therefore force control often needs robustness.

For this reason, ideas from previous sections may be combined:

$$
\boxed{
\text{Force Control}
+
\text{Robustness}
+
\text{Adaptation}
}
$$

For example, environment stiffness could be estimated online.

---

# 399–405 min — Common Student Mistakes

Let us review common mistakes.

### Mistake 1: assuming position control is always sufficient

It is not when contact force matters.

### Mistake 2: treating force and position as independent in the same constrained direction

They are physically coupled.

### Mistake 3: using too high force-control gain against a stiff surface

This can create oscillation.

### Mistake 4: ignoring force-sensor bias and tool gravity

This creates incorrect force feedback.

### Mistake 5: confusing impedance and admittance control

Impedance maps motion behavior to force response; admittance maps measured force to motion response.

### Mistake 6: ignoring coordinate frames

Force directions must be expressed in the correct contact frame.

### Mistake 7: forgetting contact-loss logic

A force controller must know when the surface disappears.

---

# 405–411 min — Comparison of Main Force-Control Methods

Let us compare the main approaches.

## Direct force control

Objective:

$$
F\rightarrow F_d
$$

Best when explicit force regulation is required.

## Hybrid position/force control

Position in some directions, force in others.

Useful for constrained contact tasks.

## Impedance control

Specify mechanical behavior:

$$
M_d\ddot e+D_d\dot e+K_de=F_{\text{ext}}
$$

Useful for compliant interaction.

## Admittance control

Measure force and generate motion.

Useful for stiff position-controlled robots and human-guided systems.

---

# 411–417 min — How Do We Choose?

For polishing a known surface:

$$
\boxed{
\text{Hybrid Position/Force Control}
}
$$

may be suitable.

For a collaborative robot being pushed by a human:

$$
\boxed{
\text{Impedance or Admittance Control}
}
$$

is often more natural.

For precise normal-force regulation:

$$
\boxed{
\text{Direct Force Control}
}
$$

may be preferred.

For uncertain assembly:

$$
\boxed{
\text{Compliant/Impedance Control}
}
$$

is often useful.

The controller should be chosen according to the interaction physics.

---

# 417–423 min — Relationship to Previous Chapters

Force control brings together almost everything we have studied.

From kinematics:

$$
J(q)
$$

From dynamics:

$$
M(q),\ C(q,\dot q),\ g(q)
$$

From planning:

$$
x_d(t)
$$

From sensing:

$$
F_{\text{measured}}
$$

From control:

$$
\tau
$$

So force control is a highly integrated robotics topic.

---

# 423–429 min — Complete Interaction-Control Architecture

A complete interaction-control system may be represented as:

$$
\boxed{
\text{Task}
\rightarrow
\text{Desired Motion and Force}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Force/Impedance Controller}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Joint Torque Commands}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Robot + Environment}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Position + Force Sensors}
}
$$

$$
\circlearrowleft
$$

Unlike free-space position control, the environment is now part of the control loop.

This is a crucial conceptual shift.

---

# 429–435 min — Environment Is Part of the Closed Loop

This point deserves emphasis.

In ordinary free-space control, the environment has little effect.

In force control, environment dynamics directly influence closed-loop behavior.

Therefore, controller stability depends not only on the robot but also on:

$$
K_e,\quad B_e
$$

and possibly contact geometry.

So:

$$
\boxed{
\text{Robot Control}
+
\text{Environment Dynamics}
=
\text{Interaction Control}
}
$$

---

# 435–441 min — Final Conceptual Example

Suppose a robot needs to wipe a curved surface.

The surface geometry is known only approximately.

A practical solution might be:

- tangential direction: trajectory control;
- surface normal: admittance force control;
- orientation: impedance control;
- contact force: 20 N;
- force safety limit: 40 N.

Now the robot can adapt to small surface errors while maintaining controlled contact.

That is a typical modern interaction-control strategy.

---

# 441–448 min — Final Summary

Let us summarize the most important equations and ideas.

A simple contact model is:

$$
\boxed{
F_e=K_e(x-x_e)+B_e\dot x
}
$$

Cartesian force maps to joint torque by:

$$
\boxed{
\tau=J^TF
}
$$

Direct force error is:

$$
\boxed{
e_F=F_d-F
}
$$

Hybrid control uses different directions for position and force.

Impedance control specifies:

$$
\boxed{
M_d\ddot e
+
D_d\dot e
+
K_de
=
F_{\text{ext}}
}
$$

Admittance control uses measured force to generate motion.

The central conceptual distinction is:

$$
\boxed{
\text{Position Control}
\rightarrow
\text{Command motion}
}
$$

$$
\boxed{
\text{Force Control}
\rightarrow
\text{Command interaction}
}
$$

and:

$$
\boxed{
\text{Impedance Control}
\rightarrow
\text{Command the relationship between motion and force}
}
$$

---

# 448–455 min — Review Questions

Please review the following questions:

1. Why is position control alone inadequate for many contact tasks?
2. How does environment stiffness relate displacement error to contact force?
3. What is a wrench?
4. What does a six-axis force/torque sensor measure?
5. How can Cartesian force be mapped into joint torque?
6. What is direct force control?
7. Why is integral action useful in force regulation?
8. What is position-based force control?
9. What is hybrid position/force control?
10. What is a selection matrix?
11. Why is hybrid control useful for polishing?
12. What is impedance control?
13. What physical meaning do $M_d$, $D_d$, and $K_d$ have?
14. What is admittance control?
15. What is the practical difference between impedance and admittance control?
16. Why are stiff environments difficult for force control?
17. How does passive compliance improve contact behavior?
18. What is series elastic actuation?
19. Why must force-sensor gravity effects be compensated?
20. Why is force filtering a trade-off?
21. How is first contact detected?
22. Why should force be ramped rather than applied instantly?
23. How does force control help peg-in-hole insertion?
24. Why is surface following naturally a hybrid motion/force problem?
25. What is a contact frame?
26. Why does friction complicate force control?
27. What is passivity?
28. Why is passivity important in physical interaction?
29. How can force be estimated without a wrist force sensor?
30. Why must force-control systems include contact-loss and overload logic?

With this section, we complete **Chapter 5: Robot Control**.

The next section is **Chapter 6. Implementation of Robot**, where we will integrate mechanism, actuators, sensors, computing hardware, communication networks, software, real-time control, calibration, safety, testing, commissioning, and complete robot-system implementation into one practical engineering framework.

## Prompt:
9/26/2026, 3:40:50 AM

next question, in more detail.

## Response:
9/26/2026, 3:40:55 AM

# Chapter 6. Implementation of Robot  
## Section 6-1. Integrated Robot System Implementation

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous chapters, we studied the major theoretical components of robotics separately.

We studied:

$$
\text{Mechanism}
$$

$$
\text{Kinematics}
$$

$$
\text{Dynamics}
$$

$$
\text{Planning}
$$

and:

$$
\text{Control}
$$

Today, we bring all of those subjects together.

A robot is not only a mechanical arm.

It is not only a controller.

It is not only software.

A practical robot is an integrated electromechanical and computational system.

A useful engineering expression is:

$$
\boxed{
\text{Robot System}
=
\text{Mechanism}
+
\text{Actuation}
+
\text{Sensing}
+
\text{Control}
+
\text{Computation}
+
\text{Software}
+
\text{Communication}
+
\text{Safety}
}
$$

The purpose of this chapter is to understand how we convert mathematical robot theory into an actual working machine.

The important question is:

> If you were given a robot design today, how would you actually build, wire, program, calibrate, test, and commission it?

That is the focus of this lecture.

---

# 0–5 min — Learning Objectives

By the end of today's lecture, you should understand:

1. the complete robot-system architecture;
2. mechanical implementation;
3. actuator and transmission selection;
4. encoder and sensor integration;
5. motor-drive architecture;
6. robot controller hardware;
7. real-time communication;
8. software architecture;
9. real-time servo execution;
10. calibration;
11. safety architecture;
12. testing and commissioning;
13. performance validation;
14. common implementation failures.

The main idea to remember is:

$$
\boxed{
\text{A successful robot is a correctly integrated system, not merely a collection of good components.}
}
$$

---

# 5–10 min — From Mathematical Model to Physical Robot

Let us start from the system level.

Suppose the robot trajectory planner generates:

$$
q_d(t),\quad
\dot q_d(t),\quad
\ddot q_d(t)
$$

The controller computes joint torque:

$$
\tau_d(t)
$$

The motor produces torque approximately according to:

$$
\tau_m=K_ti
$$

A transmission converts motor motion into joint motion.

An encoder measures:

$$
q(t)
$$

The measurement returns to the controller.

Therefore, the real chain is approximately:

$$
\boxed{
q_d
\rightarrow
\text{Motion Controller}
\rightarrow
\text{Servo Drive}
\rightarrow
\text{Motor}
\rightarrow
\text{Transmission}
\rightarrow
\text{Joint}
}
$$

and feedback is:

$$
\boxed{
\text{Encoder}
\rightarrow
\text{Servo Drive/Controller}
}
$$

This closed loop operates continuously.

---

# 10–16 min — Complete Robot Functional Architecture

Let us draw the complete architecture conceptually.

At the highest level:

$$
\boxed{
\text{Task Command}
}
$$

For example:

"Pick component A and place it at station B."

Then:

$$
\downarrow
$$

$$
\boxed{
\text{Task Planner}
}
$$

Then:

$$
\boxed{
\text{Path Planner}
}
$$

Then:

$$
\boxed{
\text{Trajectory Generator}
}
$$

Then:

$$
\boxed{
\text{Motion Controller}
}
$$

Then:

$$
\boxed{
\text{Servo Drives}
}
$$

Then:

$$
\boxed{
\text{Motors and Mechanism}
}
$$

Sensors provide feedback upward.

So the complete system is hierarchical.

---

# 16–22 min — Mechanical Implementation

The first implementation layer is mechanical.

The mechanism must provide:

- sufficient workspace;
- required degrees of freedom;
- adequate payload;
- stiffness;
- accuracy;
- speed;
- structural strength.

Important mechanical elements include:

- links;
- joints;
- bearings;
- shafts;
- reducers;
- couplings;
- brakes;
- cable-routing systems;
- end-effector interface.

The mechanical design determines many later control limitations.

For example, if structural stiffness is low, servo gain cannot simply be increased indefinitely.

So mechanical design and control design must be coordinated.

---

# 22–27 min — Structural Stiffness

Suppose a force:

$$
F
$$

creates displacement:

$$
\delta
$$

Then stiffness is:

$$
\boxed{
k=\frac{F}{\delta}
}
$$

For a robot, low stiffness causes:

- tool deflection;
- positioning error;
- vibration;
- poor machining performance.

Joint and link compliance accumulate.

A simplified end-effector displacement may be estimated from:

$$
\delta x=J(q)\delta q
$$

where joint deflection can result from gearbox and structural compliance.

Therefore high positioning accuracy requires both:

- good sensing;
- sufficient mechanical stiffness.

---

# 27–32 min — Natural Frequency

Every mechanical structure has natural frequencies.

For a simple mass-spring model:

$$
\boxed{
\omega_n=\sqrt{\frac{k}{m}}
}
$$

If the robot controller excites a structural resonance, vibration can become severe.

Therefore servo bandwidth should remain sufficiently below dominant flexible modes unless those modes are explicitly controlled.

This gives us an important systems principle:

$$
\boxed{
\text{Mechanical Dynamics}
\rightarrow
\text{Limit Achievable Control Bandwidth}
}
$$

---

# 32–38 min — Actuator Selection

The next implementation decision is the actuator.

Common robot actuators include:

- AC servo motors;
- brushless DC motors;
- direct-drive torque motors;
- linear motors;
- hydraulic actuators;
- pneumatic actuators.

For industrial manipulators, servo motors are common because they provide:

- precise torque control;
- high efficiency;
- compact size;
- mature drive technology.

The motor must satisfy requirements for:

$$
\tau_{\text{continuous}}
$$

$$
\tau_{\text{peak}}
$$

$$
\omega_{\max}
$$

and thermal limits.

---

# 38–44 min — Motor Torque Calculation

Suppose joint torque demand is:

$$
\tau_j
$$

and reduction ratio is:

$$
N=\frac{\omega_m}{\omega_j}
$$

For gearbox efficiency $\eta$:

$$
\boxed{
\tau_j
\approx
\eta N\tau_m
}
$$

Therefore motor torque is approximately:

$$
\boxed{
\tau_m
\approx
\frac{\tau_j}{\eta N}
}
$$

But we must also account for:

- motor rotor inertia;
- acceleration;
- gearbox friction.

So actuator sizing should be based on the full motion cycle, not only static load.

---

# 44–50 min — Continuous and Peak Torque

Servo motors usually have:

- continuous torque rating;
- peak torque rating.

Peak torque may be available only for short periods.

Suppose the motion cycle has torque samples:

$$
\tau_1,\tau_2,\ldots,\tau_N
$$

A useful thermal indicator is RMS torque:

$$
\boxed{
\tau_{\text{RMS}}
=
\sqrt{
\frac{1}{T}
\int_0^T \tau^2(t)\,dt
}
}
$$

The continuous motor rating should generally exceed the required RMS torque with appropriate engineering margin.

Meanwhile:

$$
\tau_{\text{peak,required}}
\le
\tau_{\text{peak,motor}}
$$

must also be satisfied.

---

# 50–55 min — Transmission Selection

Most robot joints use some transmission.

Common choices include:

- harmonic reducers;
- cycloidal reducers;
- planetary gearboxes;
- belt drives;
- ball screws.

The transmission affects:

- gear ratio;
- backlash;
- stiffness;
- efficiency;
- inertia;
- size;
- cost.

For precision robots, backlash is particularly important.

If gear backlash corresponds to angular error:

$$
\Delta\theta
$$

then Cartesian error may be approximately:

$$
\boxed{
\Delta x\approx L\Delta\theta
}
$$

for small angles.

Even small backlash can therefore cause significant tool-position error.

---

# 55–60 min — Reducer Selection Trade-Off

A high reduction ratio provides:

- higher output torque;
- lower motor-side reflected load inertia.

But it also causes:

- reduced joint speed;
- potentially more friction;
- reduced backdrivability;
- stronger reflected motor inertia at the joint.

So:

$$
\boxed{
\text{Higher Ratio}
\neq
\text{Always Better}
}
$$

The ratio should satisfy torque, speed, inertia, and control requirements simultaneously.

---

# 60–66 min — Brakes

Vertical robot joints often include holding brakes.

Why?

Suppose power is lost.

Gravity may cause the arm to fall.

The brake should hold the joint safely.

However, the brake is usually not the primary motion-control device.

During normal operation:

- the servo controls motion;
- the brake is released.

During shutdown or emergency:

- torque is reduced appropriately;
- the brake engages.

Brake timing must be coordinated carefully with servo control.

---

# 66–72 min — Encoders

Now let us discuss sensors.

The most important sensor in most manipulators is the encoder.

An encoder measures joint or motor position.

Types include:

- incremental encoder;
- absolute encoder;
- optical encoder;
- magnetic encoder.

If encoder resolution is:

$$
N
$$

counts per revolution, the nominal angular resolution is:

$$
\boxed{
\Delta\theta
=
\frac{2\pi}{N}
}
$$

Higher resolution allows finer position measurement.

However, robot accuracy is not determined by encoder resolution alone.

---

# 72–77 min — Motor-Side vs Joint-Side Encoder

Suppose the encoder is mounted on the motor.

Then:

$$
\theta_j
\approx
\frac{\theta_m}{N}
$$

But gearbox effects such as:

- backlash;
- compliance;
- transmission error

occur after the motor encoder.

Therefore, the motor encoder may not detect actual joint-side error.

A higher-performance robot may also use a joint-side encoder.

This enables:

$$
\boxed{
\text{Dual Encoder Feedback}
}
$$

Motor-side feedback can support fast servo control, while joint-side feedback improves output-position accuracy.

---

# 77–82 min — Absolute Encoders

An absolute encoder knows its position after power-up.

An incremental encoder typically measures motion relative to a reference.

Therefore an incremental system may require a homing procedure.

Absolute encoders are attractive because the robot can retain joint position through power cycles.

This improves:

- startup speed;
- safety;
- recovery after power interruption.

---

# 82–88 min — Additional Sensors

Depending on application, a robot may also use:

- joint torque sensors;
- six-axis force/torque sensors;
- cameras;
- laser scanners;
- proximity sensors;
- IMUs;
- temperature sensors;
- limit switches.

Each sensor serves a different role.

For example:

$$
\boxed{
\text{Encoder}
\rightarrow
\text{Joint Position}
}
$$

$$
\boxed{
\text{Force Sensor}
\rightarrow
\text{Interaction Force}
}
$$

$$
\boxed{
\text{Camera}
\rightarrow
\text{Environment Perception}
}
$$

Implementation requires correct synchronization and coordinate calibration among all of them.

---

# 88–94 min — Servo Drives

The servo drive is the power-electronic interface between controller and motor.

It typically performs:

- current control;
- velocity control;
- encoder processing;
- overcurrent protection;
- motor commutation.

The drive receives a command such as:

- torque;
- velocity;
- position.

Then it converts electrical power into controlled motor motion.

So the drive is not merely an amplifier.

It contains an important part of the control system.

---

# 94–100 min — Current Loop

For a servo motor:

$$
\tau_m=K_ti
$$

Therefore current control gives torque control.

The current loop must be very fast because outer loops depend on it.

Conceptually:

$$
i_d
\rightarrow
\boxed{\text{Current Controller}}
\rightarrow
\boxed{\text{Power Inverter}}
\rightarrow
\boxed{\text{Motor}}
$$

Feedback includes measured motor current.

The outer controller then sees approximately:

$$
\tau_m\approx\tau_{m,d}
$$

---

# 100–106 min — Robot Controller Hardware

The robot controller may use:

- industrial PC;
- real-time computer;
- dedicated motion-control board;
- embedded CPU;
- FPGA;
- DSP.

The controller must handle:

- trajectory interpolation;
- inverse kinematics;
- servo commands;
- communications;
- safety supervision;
- I/O;
- user interface.

For high-performance control, deterministic execution is important.

That means control computation should occur at predictable intervals.

---

# 106–112 min — Real-Time Control Cycle

Suppose the servo cycle time is:

$$
T_s
$$

Then at each cycle:

1. read encoders;
2. read sensors;
3. estimate velocities;
4. calculate trajectory reference;
5. calculate control error;
6. compute torque or velocity commands;
7. send commands to drives.

Mathematically:

$$
t_k=kT_s
$$

The controller repeats this sequence every:

$$
T_s
$$

seconds.

Missed deadlines can degrade control performance.

---

# 112–118 min — Why Determinism Matters

Suppose the intended control period is:

$$
T_s=1\text{ ms}
$$

but sometimes execution takes:

$$
1\text{ ms}
$$

and sometimes:

$$
10\text{ ms}
$$

The control timing becomes irregular.

This creates jitter.

Control algorithms generally assume reasonably consistent timing.

Therefore:

$$
\boxed{
\text{Real-Time Control}
\neq
\text{Simply Fast Computation}
}
$$

It means predictable timing.

---

# 118–124 min — Communication Networks

A multi-axis robot controller must exchange data with servo drives and sensors.

Common industrial communication systems include:

- EtherCAT;
- CAN/CANopen;
- PROFINET;
- EtherNet/IP;
- industrial Ethernet variants.

The network must carry signals such as:

- desired torque;
- desired position;
- actual position;
- status;
- fault codes.

For high-performance coordinated control, communication should be deterministic and synchronized.

---

# 124–130 min — Synchronization of Multiple Axes

Suppose six servo drives receive commands at slightly different times.

Then the joints may not move synchronously.

This can distort Cartesian motion.

Therefore multi-axis systems often use synchronized clocks or distributed clocks.

The goal is:

$$
\boxed{
t_1\approx t_2\approx\cdots\approx t_6
}
$$

for command and feedback sampling.

Accurate synchronization is particularly important for:

- high-speed contouring;
- coordinated multi-axis motion;
- force control.

---

# 130–136 min — Software Architecture

A robot software system can be organized into layers.

### Hardware abstraction

Interfaces with:

- drives;
- sensors;
- I/O.

### Servo layer

Implements:

- position control;
- velocity control;
- torque control.

### Kinematics layer

Implements:

- forward kinematics;
- inverse kinematics;
- Jacobian.

### Planning layer

Implements:

- path planning;
- trajectory generation.

### Task layer

Implements:

- pick;
- place;
- weld;
- inspect.

This layered architecture improves maintainability.

---

# 136–142 min — Separation of Real-Time and Non-Real-Time Tasks

Not every software function must run in the hard real-time loop.

For example:

### Real-time

- servo calculation;
- encoder acquisition;
- drive communication.

### Non-real-time

- graphical user interface;
- database logging;
- offline path generation;
- high-level task scheduling.

Separating these functions prevents noncritical tasks from disturbing the servo cycle.

This is a very important software-engineering principle.

---

# 142–148 min — Coordinate Frames in Implementation

A real robot system may contain many coordinate frames:

$$
\{W\}
$$

world frame,

$$
\{B\}
$$

robot base frame,

$$
\{T\}
$$

tool frame,

$$
\{C\}
$$

camera frame,

$$
\{P\}
$$

workpiece frame.

The controller must know transformations such as:

$$
{}^WT_B
$$

$$
{}^BT_T
$$

$$
{}^WT_P
$$

Implementation errors in coordinate frames are extremely common.

A mathematically correct trajectory in the wrong frame can cause completely incorrect robot motion.

---

# 148–154 min — Tool Center Point

The robot controller usually defines a tool center point, or TCP.

Suppose flange-to-tool transformation is:

$$
{}^FT_T
$$

The robot calculates the tool pose as:

$$
\boxed{
{}^BT_T
=
{}^BT_F
{}^FT_T
}
$$

If the tool length is entered incorrectly, every Cartesian tool command is incorrect.

So tool calibration is essential.

---

# 154–160 min — Tool Calibration

A common calibration objective is to determine the TCP position relative to the robot flange.

One practical method is to touch the same physical point using several different tool orientations.

The unknown TCP is solved so all observations correspond to the same world point.

Conceptually:

$$
{}^BT_F^{(k)}
{}^FT_T
=
p_{\text{fixed}}
$$

for multiple measurements $k$.

Using multiple poses improves the estimate.

---

# 160–166 min — Base-Frame Calibration

We may also need to determine the robot base relative to a workcell coordinate system.

For example, a fixture has known reference points.

The robot touches those points.

Then the controller estimates:

$$
{}^WT_B
$$

This allows programs to be written relative to the workpiece instead of raw robot joint coordinates.

This is essential in manufacturing.

---

# 166–172 min — Camera Calibration

For vision-guided robotics, we need camera calibration.

There are two major relationships.

### Intrinsic calibration

This determines camera properties such as:

- focal length;
- principal point;
- distortion.

### Extrinsic calibration

This determines camera pose relative to the robot or world.

For a camera mounted on the robot:

$$
{}^ET_C
$$

may be needed.

For a fixed camera:

$$
{}^WT_C
$$

may be needed.

Without accurate calibration, visual measurements cannot be converted into robot motion correctly.

---

# 172–178 min — Hand-Eye Calibration

A classic calibration problem is hand-eye calibration.

It is often represented as:

$$
\boxed{
AX=XB
}
$$

where:

- $A$: robot motion;
- $B$: camera-observed motion;
- $X$: unknown camera-to-robot transform.

This is a beautiful example where homogeneous transformations become directly useful in real implementation.

---

# 178–184 min — Robot Geometric Calibration

Even if the nominal DH parameters are known, the real robot has manufacturing tolerances.

Actual parameters may differ slightly:

$$
a_i+\Delta a_i
$$

$$
d_i+\Delta d_i
$$

$$
\alpha_i+\Delta\alpha_i
$$

Joint zero offsets may also exist.

Geometric calibration estimates these deviations and improves absolute accuracy.

This is different from repeatability.

---

# 184–190 min — Accuracy vs Repeatability

Let us distinguish these terms.

### Accuracy

How close the robot reaches the commanded absolute pose.

### Repeatability

How consistently the robot returns to the same pose.

A robot may have excellent repeatability but poorer absolute accuracy.

For example, it may always return to the same point but that point is 1 mm away from where the model predicts.

Calibration mainly improves accuracy.

---

# 190–196 min — Joint Zero Calibration

Every revolute joint needs a known zero reference.

Suppose true joint angle is:

$$
q_i
$$

but measured value is:

$$
q_{m,i}=q_i+\delta_i
$$

where:

$$
\delta_i
$$

is zero-offset error.

Then even a perfect kinematic model will produce incorrect end-effector pose.

So joint-zero calibration is fundamental.

---

# 196–202 min — Homing

Robots with incremental encoders must usually establish a reference after startup.

This is homing.

Methods include:

- limit switch;
- index pulse;
- hard stop;
- external reference sensor.

The homing sequence should approach the reference in a controlled manner.

Repeatable homing is essential because all later kinematics depend on correct joint reference.

---

# 202–208 min — Cable Management

One often underestimated implementation problem is cable routing.

Robot cables may carry:

- motor power;
- encoder signals;
- Ethernet;
- force-sensor signals;
- pneumatic lines.

During repeated joint motion, cables must not:

- stretch excessively;
- twist beyond limits;
- interfere with links;
- fatigue prematurely.

Cable routing therefore affects mechanical design from the beginning.

---

# 208–214 min — Electromagnetic Compatibility

Servo motors and power drives generate electrical noise.

Sensitive devices include:

- encoders;
- force sensors;
- communication networks.

Good implementation may require:

- shielding;
- grounding;
- cable separation;
- filtering;
- proper connector design.

Poor electromagnetic compatibility can create intermittent faults that are extremely difficult to diagnose.

---

# 214–220 min — Power Architecture

A robot system may contain several electrical power levels.

Examples include:

- three-phase AC input;
- servo DC bus;
- 24 V control power;
- sensor supplies.

The architecture should separate:

- high-power circuits;
- control electronics;
- safety circuits.

Protection typically includes:

- circuit breakers;
- fuses;
- overvoltage protection;
- emergency disconnects.

Power-system design is a fundamental part of robot implementation.

---

# 220–226 min — Emergency Stop

An emergency stop must bring the robot into an appropriate safe condition.

The exact behavior depends on the machine and risk assessment.

Conceptually, the emergency chain should not depend only on ordinary application software.

A safety architecture may use:

- safety relays;
- safety PLCs;
- safety-rated drive functions.

The important principle is:

$$
\boxed{
\text{Safety functions should remain effective even if ordinary control software fails.}
}
$$

---

# 226–232 min — Safe Torque Off

Many modern servo drives support a function commonly known as safe torque off.

The concept is to prevent the drive from producing motor torque through a safety-rated channel.

This differs from simply sending a zero-speed command.

A zero-speed command still depends on normal controller operation.

A safety-rated torque-disable function is designed as part of the safety architecture.

---

# 232–238 min — Mechanical Braking and Gravity

For a vertical axis, disabling motor torque may allow the arm to fall.

Therefore safety design may also require:

- mechanical brake;
- counterbalance;
- controlled deceleration.

So the correct safe state depends on the mechanism.

This again shows that safety cannot be designed independently of mechanical engineering.

---

# 238–244 min — Software Limits

The controller typically enforces joint limits:

$$
q_{i,\min}
\le
q_i
\le
q_{i,\max}
$$

and velocity limits:

$$
|\dot q_i|
\le
\dot q_{i,\max}
$$

It may also enforce Cartesian workspace limits.

However, software limits should generally not be the only protection against hazardous motion.

Physical and safety-rated protections may also be necessary.

---

# 244–250 min — Fault Detection

The controller should detect abnormal conditions such as:

- encoder failure;
- overcurrent;
- overtemperature;
- excessive following error;
- communication loss;
- collision;
- brake fault.

For example, define following error:

$$
e_f=q_d-q
$$

If:

$$
|e_f|>e_{\max}
$$

the system may stop.

A large following error can indicate:

- collision;
- actuator failure;
- overload.

---

# 250–256 min — Watchdog

A watchdog monitors whether software or communication is still operating correctly.

Suppose control messages should arrive every:

$$
T_s
$$

If messages stop arriving for too long, the system enters a safe state.

This protects against:

- controller crashes;
- network failures;
- frozen software.

Watchdogs are simple but essential.

---

# 256–262 min — Startup Sequence

A well-designed robot should have a controlled startup sequence.

For example:

1. power control electronics;
2. run diagnostics;
3. verify safety circuit;
4. read absolute encoders or perform homing;
5. verify joint limits;
6. enable servo drives;
7. release brakes;
8. enter ready state.

The order matters.

Releasing a vertical brake before servo torque is active may be unsafe.

---

# 262–268 min — Shutdown Sequence

Shutdown should also be controlled.

For example:

1. stop commanded motion;
2. reduce velocity;
3. move to safe state if required;
4. engage brakes;
5. disable torque;
6. store state;
7. remove main power.

A good shutdown strategy prevents uncontrolled motion and makes restart easier.

---

# 268–274 min — Testing Strategy

Robot testing should proceed gradually.

Do not immediately run maximum-speed Cartesian trajectories.

A sensible progression is:

### Stage 1

Test sensors and I/O.

### Stage 2

Test each motor independently.

### Stage 3

Test each joint at low speed.

### Stage 4

Verify joint directions and limits.

### Stage 5

Run multi-joint motion slowly.

### Stage 6

Test kinematics.

### Stage 7

Increase speed progressively.

### Stage 8

Test full task.

This reduces debugging risk.

---

# 274–280 min — Unit Testing of Software

Software components should be tested individually.

For example:

- forward kinematics test;
- inverse kinematics test;
- Jacobian test;
- trajectory generator test;
- communication driver test.

A useful kinematics consistency check is:

1. choose $q$;
2. compute:

$$
x=f(q)
$$

3. solve IK:

$$
q'=f^{-1}(x)
$$

4. verify an appropriate solution satisfies:

$$
f(q')\approx x
$$

This can detect many implementation errors.

---

# 280–286 min — Jacobian Validation

The analytical Jacobian can be checked numerically.

For small:

$$
\Delta q
$$

we should have approximately:

$$
\Delta x
\approx
J(q)\Delta q
$$

So one test is:

$$
J_{\text{num}}
\approx
\frac{f(q+\varepsilon e_i)-f(q)}
{\varepsilon}
$$

for each joint direction.

This numerical differentiation is very useful during software development.

---

# 286–292 min — Dynamic Model Validation

The dynamic model predicts torque:

$$
\tau_{\text{model}}
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
$$

During experiments, compare this with estimated actual actuator torque.

Large differences may indicate:

- wrong mass properties;
- friction;
- sensor errors;
- unmodeled flexibility.

Model validation is important before relying heavily on computed-torque or adaptive control.

---

# 292–298 min — Gravity Model Test

A simple test is static gravity compensation.

Command:

$$
\dot q=0
$$

$$
\ddot q=0
$$

Then predicted torque is:

$$
\boxed{
\tau=g(q)
}
$$

Measure the torque required to hold several configurations.

If the model is correct, measured and predicted gravity torques should be reasonably close.

This is a very practical validation experiment.

---

# 298–304 min — Calibration and Validation Order

An important practical rule is:

$$
\boxed{
\text{Calibrate Geometry Before Evaluating High-Level Motion Accuracy}
}
$$

If joint zero offsets or TCP calibration are wrong, there is little value in tuning advanced Cartesian control.

The usual order is:

1. sensor calibration;
2. joint calibration;
3. mechanical calibration;
4. kinematic calibration;
5. dynamic validation;
6. control tuning;
7. task validation.

---

# 304–310 min — Servo Tuning

Servo tuning should generally begin conservatively.

For one joint:

1. verify current loop;
2. tune velocity loop;
3. tune position loop;
4. test at different loads;
5. test across the joint range.

Why across the range?

Because effective inertia changes with posture.

A gain that is stable in one configuration may be aggressive in another.

---

# 310–316 min — Step Response Test

A basic servo test applies a small position step.

Observe:

- rise time;
- overshoot;
- settling time;
- oscillation.

If response is too slow:

- increase bandwidth carefully.

If response oscillates:

- increase damping;
- reduce gain.

The step should be small enough to avoid saturating the actuator during tuning.

---

# 316–322 min — Frequency Response

For more advanced tuning, frequency-response testing may be used.

The system is excited with sinusoidal commands.

Measure gain and phase versus frequency.

This helps identify:

- resonances;
- bandwidth;
- phase margin.

For flexible robot structures, frequency-domain testing can reveal mechanical modes that are not obvious from low-speed motion.

---

# 322–328 min — Tracking Test

After basic servo tuning, test trajectory tracking.

Given:

$$
q_d(t)
$$

measure:

$$
q(t)
$$

and calculate:

$$
e(t)=q_d(t)-q(t)
$$

Performance metrics may include:

$$
e_{\text{RMS}}
=
\sqrt{
\frac{1}{T}
\int_0^T
e^2(t)\,dt
}
$$

and:

$$
e_{\max}
=
\max |e(t)|
$$

This provides objective evidence of control quality.

---

# 328–334 min — Cartesian Accuracy Test

Joint tracking can be excellent while Cartesian accuracy remains poor because of calibration error.

Therefore test the tool pose using an external measurement system if high accuracy matters.

Possible external references include:

- calibrated fixtures;
- laser trackers;
- vision systems;
- coordinate-measuring equipment.

This separates servo errors from geometric-model errors.

---

# 334–340 min — Repeatability Test

To test repeatability:

1. command the robot to the same pose many times;
2. approach from representative directions;
3. measure dispersion of the final position.

Repeatability indicates the consistency of the combined:

- mechanics;
- servo control;
- sensing.

A robot with high repeatability can still require geometric calibration to improve absolute accuracy.

---

# 340–346 min — Payload Testing

The robot should be tested under expected payload conditions.

Increasing payload affects:

- acceleration capability;
- joint torque;
- braking;
- vibration;
- tracking error.

Therefore a robot validated unloaded is not automatically validated at rated payload.

Test at:

- low payload;
- nominal payload;
- maximum intended payload.

---

# 346–352 min — Thermal Testing

Motors and drives heat during operation.

A robot may perform well for five minutes but overheat after several hours.

Therefore duty-cycle testing is essential.

Monitor:

- motor temperature;
- drive temperature;
- gearbox temperature.

RMS torque and thermal behavior determine whether continuous operation is acceptable.

---

# 352–358 min — Endurance Testing

A practical robot may execute millions of cycles.

Endurance testing reveals:

- cable fatigue;
- bearing wear;
- gearbox wear;
- connector problems;
- lubrication issues.

Reliability cannot be established from short laboratory demonstrations alone.

---

# 358–364 min — Error Budget

For a precision robot, it is useful to build an error budget.

Possible error sources include:

$$
\Delta x_{\text{total}}
=
\Delta x_{\text{encoder}}
+
\Delta x_{\text{gear}}
+
\Delta x_{\text{structure}}
+
\Delta x_{\text{calibration}}
+
\Delta x_{\text{thermal}}
+\cdots
$$

In reality, errors may combine statistically rather than simply add, but the principle is useful.

It identifies which subsystem dominates accuracy.

There is little value improving encoder resolution if gearbox compliance is the dominant error.

---

# 364–370 min — System Integration Problem

This leads to one of the most important lessons in robotics.

Suppose every component is individually excellent:

- precise motor;
- excellent encoder;
- strong gearbox;
- fast computer.

The robot can still perform poorly if:

- coordinate frames are wrong;
- communication timing is inconsistent;
- calibration is poor;
- control loops are badly tuned.

So:

$$
\boxed{
\text{System Integration Quality}
}
$$

often matters more than the specification of any single component.

---

# 370–376 min — Example: Six-Axis Industrial Arm Implementation

Let us outline a complete implementation.

Suppose we want a six-axis arm.

We first define:

- payload;
- reach;
- repeatability;
- maximum speed.

Then choose:

- link dimensions;
- joint layout;
- servo motors;
- reducers;
- brakes;
- encoders.

Then design:

- servo drives;
- controller;
- communication network.

Then implement:

- forward kinematics;
- inverse kinematics;
- trajectory generation;
- servo control.

Then calibrate:

- joint zeros;
- base frame;
- TCP.

Finally validate:

- safety;
- accuracy;
- speed;
- payload.

That is the complete engineering chain.

---

# 376–382 min — Example of a Single Axis Signal Chain

Let us follow one joint command in detail.

The trajectory generator produces:

$$
q_d
$$

The position controller calculates:

$$
e=q_d-q
$$

and generates desired velocity:

$$
\dot q_c
$$

The velocity controller generates desired torque:

$$
\tau_c
$$

The torque is converted to motor current:

$$
i_d=\frac{\tau_m}{K_t}
$$

The drive produces motor current.

The motor creates torque.

The gearbox moves the joint.

The encoder measures position.

Then the cycle repeats.

This loop may occur hundreds or thousands of times each second.

---

# 382–388 min — Complete Software Execution Sequence

A single control iteration may be:

1. synchronize network;
2. read encoder positions;
3. read motor currents;
4. read force sensors;
5. estimate joint velocities;
6. update trajectory reference;
7. calculate FK/IK if needed;
8. calculate control law;
9. apply torque limits;
10. write drive commands;
11. update safety monitor;
12. log important data.

The exact ordering is important for deterministic behavior.

---

# 388–394 min — State Machine

A practical robot controller should not be just one continuous loop.

It also needs an operating state machine.

Possible states include:

$$
\boxed{
\text{Power Off}
}
$$

$$
\boxed{
\text{Initialization}
}
$$

$$
\boxed{
\text{Ready}
}
$$

$$
\boxed{
\text{Servo On}
}
$$

$$
\boxed{
\text{Running}
}
$$

$$
\boxed{
\text{Fault}
}
$$

$$
\boxed{
\text{Emergency Stop}
}
$$

Transitions between states should be clearly defined.

This makes operation predictable and safe.

---

# 394–400 min — Fault Recovery

Suppose communication fails during motion.

The controller should have a defined response.

Possible actions:

- stop trajectory generation;
- command controlled deceleration;
- disable torque;
- apply brakes;
- record fault information.

Recovery should also be defined.

For example:

1. verify fault is cleared;
2. verify joint positions;
3. restore controller state;
4. re-enable servo;
5. resume or restart task.

Undefined fault recovery is a common source of dangerous or confusing behavior.

---

# 400–406 min — Logging

Good robot systems log:

- joint positions;
- velocities;
- torque commands;
- fault status;
- network errors;
- temperatures.

Why?

Because transient faults may be impossible to diagnose after the event without recorded data.

Logging is especially useful during commissioning.

It turns a vague statement such as:

"The robot shook once"

into measurable data.

---

# 406–412 min — Timestamping

Sensor data should also be timestamped.

Suppose a camera measurement arrives 100 ms late.

If the controller treats it as current, the robot may react to an old pose.

Therefore:

$$
\boxed{
\text{Measurement}
+
\text{Timestamp}
}
$$

is more useful than the measurement alone.

This becomes increasingly important when multiple sensors operate at different rates.

---

# 412–418 min — Sensor Fusion

Some robots combine:

- encoders;
- IMU;
- vision;
- force sensors.

These measurements may have:

- different update frequencies;
- different noise;
- different delays.

Sensor fusion algorithms combine them into a consistent state estimate.

This may involve observers or filters.

The important systems concept is:

$$
\boxed{
\text{Good Control Requires Good State Estimation}
}
$$

---

# 418–424 min — Commissioning Checklist

Before final operation, a robot should be commissioned systematically.

A useful checklist includes:

- verify all electrical wiring;
- verify grounding;
- verify encoder polarity;
- verify motor direction;
- verify joint limits;
- verify emergency stops;
- verify brakes;
- verify safety zones;
- calibrate joints;
- calibrate TCP;
- verify kinematics;
- tune servos;
- validate collision model;
- validate payload;
- run endurance tests.

Skipping basic commissioning steps often creates expensive later problems.

---

# 424–430 min — Common Implementation Mistakes

Let us review the most common errors.

### Mistake 1: Designing mechanics and control independently

They strongly interact.

### Mistake 2: Choosing motors only from static torque

Dynamic and RMS torque matter.

### Mistake 3: Assuming encoder resolution equals robot accuracy

It does not.

### Mistake 4: Ignoring gearbox compliance

Motor position may differ from true joint position.

### Mistake 5: Using non-deterministic software for hard servo loops

Timing jitter can degrade control.

### Mistake 6: Ignoring coordinate-frame calibration

This causes major Cartesian errors.

### Mistake 7: Testing at full speed too early

Commissioning should progress gradually.

---

# 430–436 min — More Common Mistakes

### Mistake 8: Ignoring cable fatigue

Moving cables are mechanical components.

### Mistake 9: Using application software as the only safety layer

Safety architecture should be independent where necessary.

### Mistake 10: Tuning the robot at only one posture

Effective inertia changes with configuration.

### Mistake 11: Ignoring thermal limits

Peak torque is not continuous torque.

### Mistake 12: Failing to log system data

This makes diagnosis unnecessarily difficult.

---

# 436–442 min — Integrated Design Philosophy

A good robot-development process should iterate across disciplines.

For example:

Mechanical engineers may reduce link mass.

That reduces:

$$
M(q)
$$

and motor torque requirement.

Control engineers can then increase bandwidth.

Electrical engineers may choose higher-resolution encoders.

Software engineers may improve real-time synchronization.

So robot design should be:

$$
\boxed{
\text{Multidisciplinary}
+
\text{Iterative}
}
$$

rather than sequential and isolated.

---

# 442–448 min — From Prototype to Production Robot

A laboratory prototype only needs to work occasionally.

A production robot must work:

- reliably;
- repeatedly;
- safely;
- maintainably.

Therefore production design adds requirements for:

- diagnostics;
- connectors;
- cable life;
- enclosure;
- thermal management;
- maintainability;
- fault recovery.

This distinction is extremely important in real engineering.

---

# 448–454 min — Maintainability

A good robot should be designed so that components can be:

- inspected;
- replaced;
- recalibrated.

Examples include:

- modular servo drives;
- accessible connectors;
- replaceable cable harnesses;
- stored calibration data.

Maintenance planning should begin during design, not after the robot fails.

---

# 454–460 min — Documentation

Robot implementation should include documentation for:

- mechanical drawings;
- wiring diagrams;
- I/O lists;
- communication configuration;
- software versions;
- calibration values;
- safety settings;
- maintenance procedures.

Without documentation, future troubleshooting becomes extremely difficult.

Good engineering includes documentation as part of the system.

---

# 460–466 min — Final System Architecture Review

Let us now summarize the complete robot from top to bottom.

At the top:

$$
\boxed{
\text{Task}
}
$$

Then:

$$
\boxed{
\text{Planning}
}
$$

Then:

$$
\boxed{
\text{Trajectory Generation}
}
$$

Then:

$$
\boxed{
\text{Motion Control}
}
$$

Then:

$$
\boxed{
\text{Servo Drives}
}
$$

Then:

$$
\boxed{
\text{Motors + Transmission}
}
$$

Then:

$$
\boxed{
\text{Mechanical Robot}
}
$$

Sensors close the feedback loop.

Communication connects the subsystems.

Safety supervises the entire system.

That is the complete robot architecture.

---

# 466–472 min — Final Engineering Example

Suppose we are building a robot for machine loading.

The requirements are:

- six axes;
- 20 kg payload;
- 1.5 m reach;
- moderate positioning accuracy;
- automatic operation.

A proper implementation process is:

1. determine workspace;
2. size links;
3. calculate joint torque;
4. select motors;
5. select reducers;
6. select encoders and brakes;
7. select servo drives;
8. design electrical power system;
9. design safety system;
10. implement real-time controller;
11. implement kinematics;
12. implement planning and servo control;
13. calibrate;
14. test at low speed;
15. test full payload;
16. validate production cycle.

That is robotics as an engineering discipline.

---

# 472–478 min — Final Summary

Let us collect today's central ideas.

A practical robot is:

$$
\boxed{
\text{Mechanism}
+
\text{Actuator}
+
\text{Transmission}
+
\text{Sensors}
+
\text{Controller}
+
\text{Software}
+
\text{Network}
+
\text{Safety}
}
$$

Motor torque is related to current by:

$$
\boxed{
\tau_m=K_ti
}
$$

Gearbox output torque is approximately:

$$
\boxed{
\tau_j\approx\eta N\tau_m
}
$$

Encoder resolution is approximately:

$$
\boxed{
\Delta\theta=\frac{2\pi}{N}
}
$$

Robot geometry is implemented through transformations such as:

$$
\boxed{
{}^BT_T={}^BT_F{}^FT_T
}
$$

Control executes repeatedly at:

$$
\boxed{
t_k=kT_s
}
$$

Calibration is required because real robots differ from ideal models.

Testing must verify:

- accuracy;
- repeatability;
- tracking;
- payload;
- thermal behavior;
- endurance;
- safety.

The main lesson is:

$$
\boxed{
\text{Successful robot implementation depends on integration across all engineering disciplines.}
}
$$

---

# 478–485 min — Review Questions

Please review these questions:

1. What are the major subsystems of a complete robot?
2. Why must mechanical and control design be coordinated?
3. How does stiffness affect robot accuracy?
4. How does natural frequency limit servo bandwidth?
5. What criteria are used to select a servo motor?
6. What is RMS torque and why is it important?
7. How does a reducer affect torque and speed?
8. Why can very high gear ratios be undesirable?
9. What is the role of a holding brake?
10. What is the difference between incremental and absolute encoders?
11. Why can motor-side encoder feedback differ from actual joint motion?
12. What is dual-encoder feedback?
13. What is the role of a servo drive?
14. Why is current control closely related to torque control?
15. What does real-time control mean?
16. Why is deterministic timing important?
17. Why must multi-axis drives be synchronized?
18. What software functions belong in the hard real-time loop?
19. What is a TCP?
20. Why is tool calibration necessary?
21. What is base-frame calibration?
22. What is hand-eye calibration?
23. Why can repeatability be excellent while absolute accuracy is poor?
24. What is joint-zero calibration?
25. Why is cable management a serious robot-design issue?
26. Why is electromagnetic compatibility important?
27. Why should safety not depend only on application software?
28. What is safe torque off conceptually?
29. Why is shutdown sequence important for vertical axes?
30. What is following error?
31. Why is a watchdog necessary?
32. How should robot testing progress from first power-up to full-speed operation?
33. How can a Jacobian implementation be validated numerically?
34. How can the gravity model be tested experimentally?
35. What is the difference between accuracy and repeatability?
36. Why should servo tuning be tested across several configurations?
37. Why is payload testing necessary?
38. Why is thermal testing necessary?
39. What is an error budget?
40. Why is system integration often more important than the performance of any single component?

With this section, the main content of **Chapter 6: Implementation of Robot** is established, and we have now connected the complete course:

$$
\boxed{
\text{Mechanism}
\rightarrow
\text{Kinematics}
\rightarrow
\text{Dynamics}
\rightarrow
\text{Planning}
\rightarrow
\text{Control}
\rightarrow
\text{Implementation}
}
$$

This is the complete conceptual chain from the mechanical structure of a robot to a functioning real-world robotic system.

## Prompt:
9/26/2026, 3:45:15 AM

next question, in more detail.

## Response:
9/26/2026, 3:45:21 AM

# Section 6-2. Robot Hardware Integration: Actuators, Sensors, Drives, I/O, and Real-Time Architecture

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous section, we discussed the complete implementation of a robot system from a high-level engineering perspective.

Today, we go one level deeper.

We will focus specifically on the **hardware integration layer**:

$$
\boxed{
\text{Actuators}
+
\text{Sensors}
+
\text{Servo Drives}
+
\text{Controller}
+
\text{Communication}
+
\text{I/O}
}
$$

The main question is:

> How do we connect the mechanical robot to electronics and software so that every joint can move accurately, synchronously, and safely?

A robot may have excellent kinematics and control algorithms, but if the motor, encoder, servo drive, and communication network are integrated incorrectly, the robot will not perform well.

So today we will study the practical architecture of the robot's nervous system.

---

# 0–5 min — Learning Objectives

By the end of this lecture, you should understand:

1. the electrical architecture of a robot joint;
2. servo motor selection;
3. motor-drive matching;
4. current, velocity, and position control loops;
5. motor and joint encoders;
6. brakes and limit switches;
7. absolute-position systems;
8. joint torque sensing;
9. digital and analog I/O;
10. industrial communication buses;
11. synchronized multi-axis control;
12. real-time controller architecture;
13. wiring, grounding, and EMC;
14. startup and fault-handling logic.

---

# 5–11 min — One Robot Joint as a Mechatronic System

Let us begin with one joint.

A single robot joint is already a complete mechatronic system.

It contains:

$$
\boxed{
\text{Motor}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Transmission}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Joint Output}
}
$$

Feedback may come from:

$$
\boxed{
\text{Motor Encoder}
}
$$

and possibly:

$$
\boxed{
\text{Joint Encoder}
}
$$

The motor is powered by:

$$
\boxed{
\text{Servo Drive}
}
$$

and the servo drive receives commands from:

$$
\boxed{
\text{Robot Controller}
}
$$

So even one joint contains several tightly coupled subsystems.

---

# 11–17 min — Complete Electrical Signal Chain

A practical signal chain may be:

$$
q_d
\rightarrow
\text{Motion Controller}
$$

$$
\downarrow
$$

$$
\tau_d\text{ or }\dot q_d\text{ or }q_d
$$

$$
\downarrow
$$

$$
\text{Servo Drive}
$$

$$
\downarrow
$$

$$
i_d
$$

$$
\downarrow
$$

$$
\text{Power Inverter}
$$

$$
\downarrow
$$

$$
\text{Motor}
$$

$$
\downarrow
$$

$$
\text{Reducer}
$$

$$
\downarrow
$$

$$
q
$$

Then:

$$
q
\rightarrow
\text{Encoder}
\rightarrow
\text{Controller}
$$

This closed loop repeats continuously.

---

# 17–23 min — Servo Motor Selection

For each joint, motor selection begins with torque and speed requirements.

We need to know:

$$
\tau_{j,\text{peak}}
$$

$$
\tau_{j,\text{RMS}}
$$

$$
\omega_{j,\max}
$$

If the reduction ratio is:

$$
N=\frac{\omega_m}{\omega_j}
$$

then:

$$
\omega_m=N\omega_j
$$

and approximately:

$$
\tau_j=\eta N\tau_m
$$

Therefore:

$$
\boxed{
\tau_m
=
\frac{\tau_j}{\eta N}
}
$$

This gives a first motor torque estimate.

But we must also consider motor acceleration and reflected inertia.

---

# 23–29 min — Rotor Inertia and Load Inertia

Suppose motor rotor inertia is:

$$
J_m
$$

and load inertia at the joint is:

$$
J_L
$$

Reflected to the motor side:

$$
\boxed{
J_{L,m}
=
\frac{J_L}{N^2}
}
$$

The effective motor-side inertia becomes approximately:

$$
\boxed{
J_{\text{eq}}
=
J_m+\frac{J_L}{N^2}
}
$$

Then acceleration torque is:

$$
\boxed{
\tau_{\text{acc}}
=
J_{\text{eq}}\alpha_m
}
$$

This is why motor selection cannot be based only on static torque.

---

# 29–34 min — Inertia Ratio

A useful practical quantity is the inertia ratio:

$$
\boxed{
R_J
=
\frac{J_{L,m}}{J_m}
}
$$

If this ratio becomes very large, servo tuning becomes more difficult.

A reducer helps because:

$$
J_{L,m}
=
\frac{J_L}{N^2}
$$

So increasing $N$ reduces the load inertia seen by the motor.

But again, excessive reduction has disadvantages such as:

- friction;
- low backdrivability;
- limited speed.

---

# 34–40 min — Motor Torque-Speed Curve

Servo motors do not provide arbitrary torque at arbitrary speed.

They have a torque-speed envelope.

Typically:

- continuous torque is available over a broad region;
- peak torque is available temporarily;
- maximum speed is limited by voltage and mechanical constraints.

Therefore every operating point:

$$
(\omega_m,\tau_m)
$$

should remain inside the allowable motor-drive region.

A motor that has enough static torque but insufficient speed is still the wrong motor.

---

# 40–46 min — Regenerative Operation

Robot joints frequently decelerate.

During deceleration, mechanical energy can return to the drive.

The motor behaves as a generator.

This energy flows into the DC bus.

If the energy cannot be reused, the system may need:

- regenerative resistor;
- braking resistor;
- regenerative power unit.

Potential energy can also return during downward motion of vertical axes.

So power electronics must be sized for both motoring and regenerative operation.

---

# 46–52 min — Servo Drive Functions

The servo drive performs several important functions.

It may include:

- current regulation;
- motor commutation;
- velocity control;
- position control;
- overcurrent protection;
- overvoltage protection;
- encoder processing;
- thermal protection.

So the servo drive is a local control computer, not simply a power amplifier.

In some systems the main robot controller sends torque commands.

In others, it sends position commands and the drive performs lower-level control.

---

# 52–58 min — Cascaded Servo Loops

The classical servo architecture is:

$$
\boxed{
\text{Position Loop}
\rightarrow
\text{Velocity Loop}
\rightarrow
\text{Current Loop}
}
$$

The current loop is fastest.

The velocity loop is slower.

The position loop is slower again.

A common conceptual rule is:

$$
\boxed{
\text{Inner loop bandwidth}
>
\text{Outer loop bandwidth}
}
$$

This helps each outer loop treat the inner loop as approximately ideal.

---

# 58–64 min — Current Control

For a servo motor:

$$
\tau_m=K_ti
$$

Therefore current is directly related to torque.

Suppose desired motor torque is:

$$
\tau_d
$$

Then desired current is:

$$
\boxed{
i_d
=
\frac{\tau_d}{K_t}
}
$$

The servo drive compares:

$$
i_d-i
$$

and adjusts inverter voltage.

This is the innermost and often fastest servo loop.

---

# 64–70 min — Velocity Control

Velocity control compares:

$$
\omega_d
$$

with:

$$
\omega
$$

A PI controller may be:

$$
\boxed{
\tau_d
=
K_{pv}
(\omega_d-\omega)
+
K_{iv}
\int
(\omega_d-\omega)dt
}
$$

The integral term rejects constant torque disturbances.

A well-tuned velocity loop provides damping and predictable dynamic response.

---

# 70–76 min — Position Control

The position loop compares:

$$
q_d
$$

with:

$$
q
$$

A simple controller may generate desired velocity:

$$
\boxed{
\omega_d
=
K_{pp}(q_d-q)
+
\dot q_{ff}
}
$$

where:

$$
\dot q_{ff}
$$

is feedforward velocity.

This architecture is common because the velocity loop then handles the fast mechanical response.

---

# 76–82 min — Feedforward Terms

Feedforward improves tracking.

Position-loop velocity command may include:

$$
\dot q_{ff}
$$

The torque command may include:

$$
\tau_{ff}
=
J\ddot q_d
$$

or full inverse dynamics:

$$
\tau_{ff}
=
M(q)\ddot q_d
+
C(q,\dot q)\dot q
+
g(q)
$$

So high-performance servo systems combine:

$$
\boxed{
\text{Feedback}
+
\text{Feedforward}
}
$$

---

# 82–88 min — Motor Encoder

The motor encoder measures rotor position:

$$
\theta_m
$$

With gear ratio $N$:

$$
q
\approx
\frac{\theta_m}{N}
$$

This gives high effective output resolution.

If the motor encoder has:

$$
N_e
$$

counts per revolution, the approximate output angular resolution becomes:

$$
\boxed{
\Delta q
=
\frac{2\pi}{N N_e}
}
$$

ignoring transmission error.

This can be extremely small.

But high resolution does not automatically mean high output accuracy.

---

# 88–94 min — Transmission Error

Suppose:

$$
q_{\text{true}}
=
\frac{\theta_m}{N}
+
\varepsilon_g
$$

where:

$$
\varepsilon_g
$$

represents:

- gearbox transmission error;
- backlash;
- compliance.

The motor encoder cannot directly observe this output error.

That is why joint-side sensing can be valuable.

---

# 94–100 min — Joint-Side Encoder

A joint encoder directly measures:

$$
q
$$

after the reducer.

Then the controller can distinguish:

$$
\theta_m/N
$$

from actual:

$$
q
$$

The difference can be related to transmission deformation:

$$
\Delta\theta
=
\frac{\theta_m}{N}-q
$$

If gearbox stiffness is:

$$
K_t
$$

then transmitted torque may be estimated approximately as:

$$
\boxed{
\tau
=
K_t\Delta\theta
}
$$

This idea is important in torque sensing and flexible-joint control.

---

# 100–106 min — Dual Encoder Control

With two encoders:

- motor-side encoder;
- joint-side encoder;

we can use:

- motor encoder for fast velocity control;
- joint encoder for precise output-position correction.

This helps compensate for:

- gearbox error;
- torsional compliance;
- backlash effects.

However, the control design becomes more complex because the motor and load are no longer treated as one rigid body.

---

# 106–112 min — Absolute Encoder Integration

Absolute encoders provide joint position immediately after power-up.

But the controller must correctly manage:

- encoder multi-turn count;
- zero offset;
- gear ratio;
- joint direction.

The conversion may be:

$$
\boxed{
q_i
=
s_i
\frac{\theta_{enc,i}-\theta_{0,i}}
{N_i}
}
$$

where:

- $s_i=\pm1$ defines direction;
- $\theta_{0,i}$ is calibration offset.

An incorrect sign can make feedback positive instead of negative, which is dangerous.

---

# 112–118 min — Limit Switches

Even with absolute encoders, physical limit switches may be used.

They can provide:

- homing reference;
- overtravel protection.

Software limits may be:

$$
q_{i,\min}^{sw}
\le
q_i
\le
q_{i,\max}^{sw}
$$

Physical limits should generally be outside normal software limits.

This creates layers of protection.

---

# 118–124 min — Mechanical Stops

Mechanical hard stops provide a final physical boundary.

But they should not normally be hit during operation.

Repeated impact against hard stops can damage:

- bearings;
- reducers;
- links.

So we may have:

$$
\boxed{
\text{Normal Travel}
}
$$

inside:

$$
\boxed{
\text{Software Limit}
}
$$

inside:

$$
\boxed{
\text{Safety Limit}
}
$$

inside:

$$
\boxed{
\text{Mechanical Stop}
}
$$

Conceptually, this provides multiple protection layers.

---

# 124–130 min — Brake Integration

A motor brake often has two states:

- energized and released;
- de-energized and engaged.

This fail-safe approach means loss of power causes the brake to engage.

But brake timing matters.

For startup:

1. establish servo torque;
2. release brake;
3. begin motion.

For shutdown:

1. stop motion;
2. hold with servo torque;
3. engage brake;
4. remove motor torque.

This prevents gravity-driven motion.

---

# 130–136 min — Torque Sensors

Some modern robots use joint torque sensing.

Possible methods include:

- strain gauges;
- torsion elements;
- series elastic elements.

If torsional stiffness is:

$$
K_s
$$

and twist is:

$$
\Delta\theta
$$

then:

$$
\boxed{
\tau=K_s\Delta\theta
}
$$

Torque sensing is valuable for:

- collision detection;
- force control;
- compliant control.

---

# 136–142 min — Force/Torque Sensor

A wrist six-axis force/torque sensor measures:

$$
w=
\begin{bmatrix}
F_x\\F_y\\F_z\\M_x\\M_y\\M_z
\end{bmatrix}
$$

This sensor must be integrated carefully because it is sensitive to:

- overload;
- cable noise;
- tool weight;
- temperature.

The robot software usually performs:

- bias subtraction;
- gravity compensation;
- coordinate transformation.

---

# 142–148 min — Digital I/O

Robot systems also require simple digital signals.

Examples include:

- gripper open;
- gripper closed;
- part present;
- machine ready;
- door closed;
- cycle start.

A digital input is typically:

$$
0/1
$$

A digital output may command:

- relay;
- valve;
- indicator.

Although simple, I/O logic is essential for system integration.

---

# 148–154 min — Analog I/O

Some devices use analog signals such as:

$$
0\text{–}10\text{ V}
$$

or:

$$
4\text{–}20\text{ mA}
$$

These may represent:

- pressure;
- force;
- speed;
- displacement.

Analog systems are vulnerable to:

- noise;
- offset;
- ground loops.

So modern systems increasingly prefer digital industrial communication when available.

---

# 154–160 min — Industrial Fieldbus

Robots use fieldbus networks to connect:

- servo drives;
- remote I/O;
- sensors;
- safety devices.

Examples include:

- EtherCAT;
- CANopen;
- PROFINET;
- EtherNet/IP.

The key requirements are:

- deterministic timing;
- synchronization;
- low latency;
- diagnostics.

---

# 160–166 min — EtherCAT-Type Architecture

In a synchronized industrial Ethernet architecture, the controller may send process data cyclically.

For each axis:

$$
q_d,\ \dot q_d,\ \tau_d
$$

may be transmitted.

The drive returns:

$$
q,\ \dot q,\ i,\ \text{status}
$$

The system aims for all drives to update at the same synchronized time.

This is very important for coordinated motion.

---

# 166–172 min — Distributed Clocks

Suppose each servo drive has a slightly different local clock.

Over time, their timing drifts.

Distributed clock synchronization reduces this error.

The aim is that all drives sample and update approximately simultaneously:

$$
t_1\approx t_2\approx \cdots \approx t_n
$$

Without synchronization, a six-axis robot may experience contour error even if each individual axis is accurate.

---

# 172–178 min — Cyclic Data Exchange

A typical real-time cycle may be:

1. controller computes commands;
2. commands are transmitted to drives;
3. drives apply commands;
4. encoders are sampled;
5. feedback is returned;
6. controller computes next cycle.

This happens repeatedly at fixed period:

$$
T_s
$$

For example, the architecture may use sub-millisecond or millisecond-scale cycles depending on system requirements.

The precise rate is less important than deterministic timing.

---

# 178–184 min — Real-Time Operating System

A general-purpose operating system may occasionally delay a control thread.

A real-time operating system is designed to reduce unpredictable latency.

Key concepts include:

- priority scheduling;
- deterministic interrupts;
- bounded latency.

For servo control:

$$
\boxed{
\text{Predictable timing}
}
$$

is usually more important than raw average computational speed.

---

# 184–190 min — Control Thread Structure

A real-time control thread may execute:

$$
\boxed{
\text{Read}
\rightarrow
\text{Estimate}
\rightarrow
\text{Plan}
\rightarrow
\text{Control}
\rightarrow
\text{Write}
}
$$

More precisely:

1. read feedback;
2. update state estimate;
3. interpolate trajectory;
4. compute control law;
5. apply limits;
6. send command.

This sequence should complete before the next deadline.

---

# 190–196 min — Priority Separation

Not every task should have equal software priority.

High priority:

- servo loop;
- safety supervision;
- drive communication.

Lower priority:

- graphical interface;
- data logging;
- file writing.

If the user interface blocks the servo loop, the architecture is poor.

This is why real-time and non-real-time software should be separated.

---

# 196–202 min — Watchdog Architecture

A watchdog checks whether critical software remains responsive.

Suppose the servo controller should update every:

$$
T_s
$$

If updates stop for longer than a defined interval, the watchdog can trigger a controlled fault.

This protects against:

- software crash;
- deadlock;
- communication failure.

Watchdog logic should be simple and independent where possible.

---

# 202–208 min — Fault State Machine

A robot controller should explicitly handle fault states.

A simplified state machine is:

$$
\boxed{
\text{Disabled}
}
$$

$$
\rightarrow
\boxed{
\text{Ready}
}
$$

$$
\rightarrow
\boxed{
\text{Servo Enabled}
}
$$

$$
\rightarrow
\boxed{
\text{Running}
}
$$

and if a fault occurs:

$$
\boxed{
\text{Fault}
}
$$

Then recovery may require:

- fault removal;
- acknowledgement;
- reinitialization.

This avoids unpredictable behavior.

---

# 208–214 min — Communication Loss

What should happen if the controller loses communication with a servo drive?

Possible safe responses include:

- hold last command briefly;
- controlled deceleration;
- disable torque;
- engage brake.

The correct choice depends on mechanism and safety architecture.

A vertical axis may require different handling from a horizontal axis.

So communication fault logic must be designed per machine.

---

# 214–220 min — Encoder Fault

Suppose an encoder becomes invalid.

Without position feedback, closed-loop control cannot continue safely.

A good controller detects:

- impossible position jump;
- signal loss;
- checksum error;
- inconsistent redundant sensor data.

Then the drive enters a predefined safe state.

Sensor plausibility checking is an important implementation feature.

---

# 220–226 min — Current and Torque Limits

Drives typically enforce current limits.

Because:

$$
\tau_m=K_ti
$$

current limit is effectively torque limit.

This protects:

- motor windings;
- inverter;
- gearbox;
- mechanical structure.

A controller should know these limits because commanding unreachable torque creates tracking error and can destabilize higher-level logic.

---

# 226–232 min — Velocity and Position Limits

Similarly:

$$
|\omega_m|
\le
\omega_{m,\max}
$$

and:

$$
q_{\min}\le q\le q_{\max}
$$

must be enforced.

For a trajectory planner, constraints should be incorporated before commands reach the drive.

The servo drive still provides a lower-level final protection.

This layered approach is important.

---

# 232–238 min — Power Supply and DC Bus

Servo drives often share a DC bus.

When one joint accelerates, it consumes energy.

When another decelerates, it may regenerate energy.

A shared bus can allow some energy exchange among axes.

This can improve efficiency.

But the DC bus must still handle peak voltage and current.

If regenerated energy exceeds what can be absorbed, a braking resistor or regenerative unit is required.

---

# 238–244 min — Grounding

Grounding is one of the most common sources of integration problems.

Poor grounding can cause:

- encoder noise;
- communication faults;
- force-sensor drift;
- unexpected drive trips.

A good grounding strategy uses clear separation between:

- protective earth;
- power return;
- signal reference;
- shield connections.

The exact implementation depends on hardware, but the general principle is to prevent large power currents from flowing through sensitive signal paths.

---

# 244–250 min — Shielding

Motor cables carry high-frequency switching currents.

Encoder cables carry sensitive low-level signals.

They should not be routed carelessly together.

Shielded cables are often used for:

- motor power;
- encoder feedback;
- communication.

Shield termination must also be designed correctly.

A shield connected poorly can become ineffective.

---

# 250–256 min — Cable Routing

Power and signal cables should be separated where practical.

Avoid long parallel runs of:

- high-current motor cable;
- encoder cable.

If they must cross, crossing at approximately right angles can reduce electromagnetic coupling.

Robot moving cables also need mechanical protection.

So electrical routing and mechanical cable management must be designed together.

---

# 256–262 min — Connector Design

Robot connectors must tolerate:

- vibration;
- repeated maintenance;
- current load;
- environmental exposure.

Poor connectors can cause intermittent failures.

Intermittent faults are among the hardest problems to diagnose.

So connector quality and strain relief are important implementation details.

---

# 262–268 min — Temperature Sensors

Motors and drives often include temperature sensing.

If temperature exceeds a limit:

$$
T>T_{\max}
$$

the controller may:

- reduce allowable torque;
- stop the robot.

Thermal protection is especially important because motor continuous torque is temperature-dependent.

Peak torque does not imply unlimited duty cycle.

---

# 268–274 min — Brake Resistor Temperature

Braking resistors can also overheat if the robot performs frequent deceleration.

Suppose a high-inertia axis repeatedly accelerates and stops.

Regenerative energy may be substantial.

So thermal design must include:

- motors;
- drives;
- resistors;
- control cabinet.

System-level thermal analysis is essential.

---

# 274–280 min — Cabinet Architecture

A robot control cabinet may contain:

- main disconnect;
- breakers;
- contactors;
- safety relays or safety PLC;
- servo drives;
- DC power supplies;
- industrial computer;
- network switches;
- terminal blocks.

Good cabinet design considers:

- cooling;
- service access;
- EMC;
- separation of power and signal wiring.

---

# 280–286 min — Cooling

Electronic components generate heat.

Common cooling methods include:

- natural convection;
- forced-air fans;
- heat exchangers;
- cabinet air conditioning.

If the cabinet overheats:

- drives may derate;
- computers may become unreliable.

Thermal management is part of control-system reliability.

---

# 286–292 min — Redundant Sensors

For safety-critical functions, one sensor may not be sufficient.

Redundant sensors can provide cross-checking.

For example:

- dual encoder channels;
- dual limit switches;
- redundant safety inputs.

The system can compare:

$$
q^{(1)}
$$

and:

$$
q^{(2)}
$$

If:

$$
|q^{(1)}-q^{(2)}|>\varepsilon
$$

a fault is declared.

This is a basic redundancy principle.

---

# 292–298 min — Sensor Plausibility

Even without physical redundancy, software can perform plausibility checks.

For example, if joint velocity suddenly jumps from:

$$
1\text{ rad/s}
$$

to:

$$
1000\text{ rad/s}
$$

within one sample, the measurement is likely invalid.

So we can check:

$$
|\Delta q|
\le
\Delta q_{\max}
$$

$$
|\Delta \dot q|
\le
\Delta \dot q_{\max}
$$

This improves fault detection.

---

# 298–304 min — Time Synchronization of Sensors

Suppose encoder data are sampled at time:

$$
t_k
$$

but vision data correspond to:

$$
t_k-80\text{ ms}
$$

If these are combined without accounting for time offset, the estimated robot-object relationship is wrong.

Therefore every sensor measurement should ideally carry a timestamp.

Sensor fusion depends on accurate time alignment.

---

# 304–310 min — High-Level Controller and Drive Modes

Servo drives may support several control modes.

### Position mode

Controller sends:

$$
q_d
$$

### Velocity mode

Controller sends:

$$
\dot q_d
$$

### Torque mode

Controller sends:

$$
\tau_d
$$

The choice determines where the control intelligence resides.

Torque mode gives the main robot controller maximum freedom but requires strong real-time performance.

Position mode simplifies integration but hides lower-level dynamics.

---

# 310–316 min — When to Use Position Mode

Position mode is convenient when:

- standard industrial motion is sufficient;
- servo drive already has good tuning;
- application does not require direct torque control.

Advantages:

- simple integration;
- mature drive functions.

Limitations:

- less direct access to interaction torque.

---

# 316–322 min — When to Use Torque Mode

Torque mode is attractive for:

- impedance control;
- force control;
- advanced nonlinear control;
- research robots.

The main controller directly computes:

$$
\tau_d
$$

But this requires:

- fast deterministic network;
- accurate dynamic model;
- robust safety limits.

So torque mode provides flexibility at the cost of greater responsibility at the main controller.

---

# 322–328 min — Hybrid Architectures

Some systems use torque control internally while exposing position commands externally.

Others use joint torque control for selected joints and position control for others.

There is no single architecture suitable for every robot.

The design should reflect:

- task;
- performance;
- hardware capability;
- safety requirements.

---

# 328–334 min — Joint Commissioning

When commissioning a new joint, a careful sequence is:

1. verify wiring;
2. verify encoder signal;
3. verify motor phase/commutation;
4. command very small torque;
5. verify motor direction;
6. verify encoder direction;
7. tune current loop;
8. tune velocity loop;
9. tune position loop;
10. test brake.

Do not start with full-speed operation.

---

# 334–340 min — Checking Feedback Sign

A critical test is feedback sign.

Suppose a positive torque causes:

$$
q
$$

to increase.

Then positive position error should command torque that reduces the error.

If encoder sign or motor sign is reversed incorrectly, feedback becomes positive.

Then:

$$
e\rightarrow\text{larger}
$$

instead of smaller.

This can cause immediate runaway.

Therefore sign verification must be done at very low energy.

---

# 340–346 min — Homing Sequence

If incremental encoders are used, homing may proceed as:

1. move slowly toward reference switch;
2. detect switch;
3. reverse slightly;
4. approach again slowly;
5. detect index pulse;
6. set calibrated zero.

The second slow approach improves repeatability.

The exact sequence depends on the mechanism.

---

# 346–352 min — Absolute Encoder Zeroing

With absolute encoders, the controller still needs joint-zero calibration.

If absolute encoder reading is:

$$
\theta_a
$$

and physical joint zero corresponds to:

$$
\theta_0
$$

then:

$$
\boxed{
q
=
\theta_a-\theta_0
}
$$

after applying gear ratio and sign.

So "absolute" does not mean "already mechanically calibrated."

---

# 352–358 min — Multi-Axis Commissioning

After individual joints are validated:

1. move two axes together slowly;
2. verify coordinated direction;
3. test all axes at low speed;
4. check collisions;
5. validate forward kinematics;
6. validate inverse kinematics;
7. increase speed gradually.

This staged approach helps isolate problems.

---

# 358–364 min — Synchronized Motion Test

A useful test is to command a Cartesian straight line.

If all axes are synchronized properly, the tool should follow the expected path.

If one axis lags due to communication or tuning, contour error appears.

This test verifies both:

- servo synchronization;
- kinematic implementation.

---

# 364–370 min — Following Error

Define:

$$
\boxed{
e_i(t)=q_{d,i}(t)-q_i(t)
}
$$

Each axis should maintain acceptable following error.

A threshold can be defined:

$$
|e_i|<e_{i,\max}
$$

If exceeded, the system may trigger a fault.

This protects against:

- collision;
- motor failure;
- overload;
- lost synchronization.

---

# 370–376 min — Data Logging During Commissioning

During testing, log:

$$
q_d,\ q,\ \dot q,\ \tau_d,\ i,\ \text{status}
$$

This allows us to answer questions such as:

- Was the error caused by torque saturation?
- Did the velocity loop oscillate?
- Was network timing irregular?

Without logging, debugging becomes guesswork.

---

# 376–382 min — Example: Diagnosing Oscillation

Suppose joint 2 vibrates during fast motion.

Possible causes include:

- excessive position gain;
- insufficient damping;
- gearbox resonance;
- encoder noise;
- structural flexibility.

Data should be examined in both time and frequency domains.

If oscillation frequency corresponds to a mechanical resonance, lowering control bandwidth or adding filtering may help.

---

# 382–388 min — Notch Filters

Servo drives often include notch filters.

Suppose a resonance occurs near:

$$
\omega_r
$$

A notch filter reduces control-loop gain around that frequency.

This can allow higher servo gain elsewhere without exciting the resonance.

But excessive filtering introduces phase lag.

So notch filters should be used carefully.

---

# 388–394 min — Low-Pass Filtering

Velocity estimates and torque sensor signals may require low-pass filtering.

A simple first-order filter is:

$$
\boxed{
H(s)
=
\frac{\omega_c}{s+\omega_c}
}
$$

The cutoff frequency:

$$
\omega_c
$$

should be high enough to preserve useful dynamics but low enough to reduce noise.

Again we face a trade-off between noise reduction and delay.

---

# 394–400 min — Functional Safety Integration

Safety signals may travel through a dedicated safety system.

Typical safety functions can include:

- emergency stop;
- protective stop;
- door interlock;
- safe torque disable;
- safe speed monitoring.

The safety controller should be architecturally separated from ordinary application logic where appropriate.

This reduces the risk that a software bug disables a critical safety function.

---

# 400–406 min — Safe Motion Monitoring

A safety system may monitor:

$$
|\dot q_i|
$$

or Cartesian speed.

If speed exceeds a permitted limit in a restricted mode, the system triggers a safe reaction.

This is useful in:

- manual teaching;
- collaborative operation;
- maintenance.

Safety monitoring therefore depends on reliable sensors and independent supervision.

---

# 406–412 min — Electrical Isolation

Some I/O and communication channels use galvanic isolation.

This helps prevent:

- ground loops;
- high-voltage faults;
- common-mode noise.

Isolation is particularly important between:

- industrial power circuits;
- sensitive computing electronics.

It improves reliability and operator protection.

---

# 412–418 min — Power-Up Diagnostics

Before enabling servos, the controller should check:

- encoder validity;
- drive status;
- bus voltage;
- emergency stop state;
- brake status;
- communication status;
- joint position plausibility.

Only if all checks pass should:

$$
\boxed{
\text{Servo Enable}
}
$$

be permitted.

This prevents uncontrolled startup.

---

# 418–424 min — Fault Logging

When a fault occurs, record:

- timestamp;
- joint states;
- torque/current;
- drive fault code;
- communication status.

This creates a fault history.

For intermittent industrial problems, a detailed fault log can save many hours of troubleshooting.

---

# 424–430 min — Hardware-in-the-Loop Testing

Before connecting the full robot, parts of the controller can be tested using simulation or hardware-in-the-loop systems.

For example:

- real controller;
- simulated robot plant.

This allows testing of:

- trajectory logic;
- communication;
- fault responses.

It reduces risk during early commissioning.

---

# 430–436 min — Digital Twin Concept

A digital model can run alongside the physical robot.

It may estimate:

- expected joint motion;
- collision state;
- torque demand.

The physical robot can be compared against the model.

Large discrepancy may indicate:

- mechanical fault;
- payload change;
- sensor error.

This is one modern direction in robot implementation.

---

# 436–442 min — Maintainability of Hardware

Good hardware integration should make replacement easy.

For example:

- plug-in drives;
- standardized connectors;
- accessible terminal blocks;
- labeled cables.

After replacing a servo motor or encoder, the system should have a clear recalibration procedure.

Maintainability should be designed from the beginning.

---

# 442–448 min — Spare Parts and Configuration Management

A production robot should maintain records of:

- drive firmware version;
- motor model;
- encoder type;
- calibration offsets;
- communication settings.

If a drive is replaced with a different firmware configuration, behavior may change.

So hardware configuration management is as important as software version control.

---

# 448–454 min — Complete Single-Joint Example

Let us summarize one complete joint.

Suppose we have:

- servo motor;
- reducer ratio $N=100$;
- motor encoder;
- output brake;
- servo drive.

The trajectory generator commands:

$$
q_d(t)
$$

The position controller produces:

$$
\omega_d
$$

The velocity controller produces:

$$
\tau_d
$$

Motor current command is:

$$
i_d=\frac{\tau_d}{K_t}
$$

The motor produces:

$$
\tau_m=K_ti
$$

The gearbox generates approximately:

$$
\tau_j=\eta N\tau_m
$$

The encoder measures:

$$
\theta_m
$$

and output position is estimated:

$$
q\approx\frac{\theta_m}{N}
$$

Then the control cycle repeats.

That is one servo axis.

A six-axis robot contains six such interacting axes.

---

# 454–460 min — Complete Multi-Axis Architecture

For six axes:

$$
q=
\begin{bmatrix}
q_1\\q_2\\q_3\\q_4\\q_5\\q_6
\end{bmatrix}
$$

The central controller generates synchronized commands:

$$
q_d(t)
$$

The communication network distributes them to six drives.

The drives return synchronized feedback.

The motion controller evaluates:

$$
e(t)=q_d(t)-q(t)
$$

and updates the next commands.

The key word is:

$$
\boxed{
\text{Synchronization}
}
$$

Without it, coordinated Cartesian motion deteriorates.

---

# 460–466 min — Engineering Checklist for Hardware Integration

Before declaring the robot hardware complete, verify:

- motor torque margin;
- motor speed margin;
- RMS thermal margin;
- reducer torque rating;
- encoder resolution;
- encoder absolute range;
- brake capacity;
- drive current rating;
- regenerative capacity;
- network cycle time;
- synchronization accuracy;
- grounding;
- EMC;
- safety I/O;
- cooling;
- maintenance access.

This is the real engineering behind robot implementation.

---

# 466–472 min — Common Student Mistakes

Let us review the most common mistakes.

### Mistake 1: Selecting the motor from static torque only

Dynamic torque and RMS heating matter.

### Mistake 2: Ignoring inertia ratio

Servo stability may become difficult.

### Mistake 3: Assuming motor encoder equals joint position

Transmission error exists.

### Mistake 4: Ignoring brake sequencing

Vertical axes can move unexpectedly.

### Mistake 5: Treating communication timing as unimportant

Multi-axis synchronization depends on it.

### Mistake 6: Routing motor and encoder cables together carelessly

This can create noise.

### Mistake 7: Treating safety signals as ordinary application I/O

Safety requires dedicated design.

---

# 472–478 min — Further Common Mistakes

### Mistake 8: Ignoring regenerative energy

DC bus overvoltage can occur during deceleration.

### Mistake 9: Ignoring cabinet temperature

Drives may derate or fault.

### Mistake 10: Enabling all joints before checking feedback direction

This can cause runaway motion.

### Mistake 11: Failing to timestamp sensor data

Sensor fusion becomes inaccurate.

### Mistake 12: Tuning at full speed immediately

Commissioning should increase energy gradually.

---

# 478–485 min — Final Summary

Let us collect the main equations.

Motor torque:

$$
\boxed{
\tau_m=K_ti
}
$$

Reducer relationship:

$$
\boxed{
\omega_m=N\omega_j
}
$$

$$
\boxed{
\tau_j\approx\eta N\tau_m
}
$$

Reflected inertia:

$$
\boxed{
J_{L,m}
=
\frac{J_L}{N^2}
}
$$

Motor-side total inertia:

$$
\boxed{
J_{\text{eq}}
=
J_m+\frac{J_L}{N^2}
}
$$

Encoder resolution:

$$
\boxed{
\Delta\theta
=
\frac{2\pi}{N_e}
}
$$

Servo hierarchy:

$$
\boxed{
\text{Position}
\rightarrow
\text{Velocity}
\rightarrow
\text{Current}
}
$$

Real-time cycle:

$$
\boxed{
\text{Read}
\rightarrow
\text{Compute}
\rightarrow
\text{Write}
}
$$

repeated every:

$$
T_s
$$

The overall hardware architecture is:

$$
\boxed{
\text{Controller}
\leftrightarrow
\text{Network}
\leftrightarrow
\text{Servo Drive}
\leftrightarrow
\text{Motor}
\leftrightarrow
\text{Reducer}
\leftrightarrow
\text{Robot Joint}
}
$$

---

# 485–490 min — Review Questions

Please review these questions:

1. What subsystems are contained in one robot joint?
2. Why must motor selection consider both torque and speed?
3. What is reflected inertia?
4. What is the inertia ratio?
5. Why does a gearbox make servo control easier in some cases?
6. What is the motor torque-current relationship?
7. Why is the current loop the innermost loop?
8. What is the role of the velocity loop?
9. What is the role of the position loop?
10. Why is feedforward useful?
11. What is the difference between motor-side and joint-side encoders?
12. Why can dual encoders improve precision?
13. What is the purpose of an absolute encoder?
14. Why are software limits and mechanical stops both needed?
15. Why must brake timing be coordinated with servo torque?
16. How can joint torque be measured from torsional deformation?
17. What is the role of digital I/O?
18. Why is deterministic communication important?
19. What does multi-axis synchronization mean?
20. Why is a real-time operating system useful?
21. What is a watchdog?
22. What should happen during communication loss?
23. Why is grounding critical?
24. Why should motor and encoder cables be separated?
25. What is regenerative energy?
26. Why must thermal behavior be considered?
27. What is the difference between position mode and torque mode?
28. Why must feedback direction be checked at low energy?
29. What is following error?
30. Why is logging important during commissioning?

The next section can naturally be **6-3. Robot Software, Real-Time Control, Calibration, and Commissioning**, where we can go deeper into software architecture, coordinate management, control-loop implementation, trajectory execution, calibration mathematics, fault handling, and systematic commissioning of a complete robot.

## Prompt:
9/26/2026, 3:49:39 AM

next question, in more detail.

## Response:
9/26/2026, 3:49:45 AM

# Section 6-3. Robot Software, Real-Time Control, Calibration, and Commissioning

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous section, we examined the robot hardware layer in detail:

- motors;
- reducers;
- encoders;
- servo drives;
- brakes;
- I/O;
- communication networks;
- real-time hardware.

Today, we focus on the software and system-integration side.

The main question is:

> How do we turn the hardware into a coordinated robotic system that knows where it is, knows where it should go, computes the required motion in real time, detects faults, and can be calibrated and commissioned reliably?

The central implementation chain is:

$$
\boxed{
\text{Sensor Data}
\rightarrow
\text{State Estimation}
\rightarrow
\text{Kinematics}
\rightarrow
\text{Trajectory}
\rightarrow
\text{Control}
\rightarrow
\text{Actuator Command}
}
$$

But around this control chain, we also need:

$$
\boxed{
\text{Calibration}
+
\text{State Management}
+
\text{Diagnostics}
+
\text{Safety}
+
\text{Logging}
}
$$

Today we will study all of these parts in detail.

---

# 0–6 min — Learning Objectives

By the end of this lecture, you should understand:

1. the software architecture of a robot controller;
2. real-time and non-real-time software separation;
3. the robot state machine;
4. servo-loop execution;
5. trajectory buffering and interpolation;
6. coordinate-frame management;
7. forward and inverse kinematics implementation;
8. calibration of joint zeros, TCP, and base frame;
9. geometric calibration;
10. sensor calibration;
11. fault detection and recovery;
12. logging and diagnostics;
13. commissioning methodology;
14. validation of the complete robot system.

---

# 6–12 min — Robot Software Is More Than a Control Algorithm

Students sometimes imagine robot software as one control equation:

$$
\tau=K_pe+K_d\dot e
$$

But a real robot controller requires much more.

At minimum, software must handle:

- startup;
- configuration;
- sensor acquisition;
- coordinate transformations;
- trajectory interpolation;
- servo control;
- communication;
- fault detection;
- user commands;
- shutdown.

So a robot software system is better represented as a layered architecture.

---

# 12–18 min — Layered Software Architecture

A typical architecture may contain:

### Layer 1 — Hardware abstraction

This communicates with:

- encoders;
- drives;
- I/O;
- force sensors.

### Layer 2 — Real-time servo layer

This computes:

$$
q_d,\quad \dot q_d,\quad \tau_d
$$

### Layer 3 — Motion layer

This performs:

- trajectory interpolation;
- kinematics;
- motion blending.

### Layer 4 — Planning layer

This performs:

- path planning;
- collision checking.

### Layer 5 — Task layer

This interprets commands such as:

- pick;
- place;
- inspect;
- weld.

This layering makes the software easier to test and maintain.

---

# 18–24 min — Hardware Abstraction Layer

The hardware abstraction layer provides a common interface.

For example, the upper software should not need to know whether joint 1 uses one type of servo drive and joint 2 uses another.

Instead, it may use functions conceptually like:

$$
\text{readPosition}(i)
$$

$$
\text{readVelocity}(i)
$$

$$
\text{commandTorque}(i,\tau_i)
$$

This reduces dependency between high-level algorithms and specific hardware.

It also simplifies simulation.

The same control software can potentially run with:

- real hardware;
- simulated hardware.

---

# 24–30 min — Real-Time vs Non-Real-Time Software

This distinction is essential.

## Real-time tasks

Examples:

- reading encoders;
- updating servo control;
- sending drive commands;
- safety monitoring.

These must meet strict timing deadlines.

## Non-real-time tasks

Examples:

- graphical user interface;
- file logging;
- database access;
- offline path planning.

These tasks can tolerate timing variation.

A poor software design allows a slow graphical function to delay the servo loop.

A good design separates them.

---

# 30–36 min — Servo Cycle

Suppose the servo period is:

$$
T_s
$$

At cycle $k$:

$$
t_k=kT_s
$$

A typical execution sequence is:

1. read input process data;
2. read encoder positions;
3. estimate velocities;
4. update trajectory reference;
5. calculate control law;
6. enforce limits;
7. transmit commands;
8. update diagnostics.

This must finish before:

$$
t_{k+1}
$$

If computation exceeds the deadline, the controller experiences an overrun.

---

# 36–42 min — Servo Overrun

Suppose:

$$
T_s=1\text{ ms}
$$

but one computation requires:

$$
1.4\text{ ms}
$$

Then the next cycle is already late.

Repeated overruns can cause:

- timing jitter;
- communication faults;
- poor control;
- instability.

Therefore real-time software should avoid unpredictable operations such as:

- dynamic memory allocation;
- blocking file access;
- slow network calls

inside the hard servo loop.

---

# 42–48 min — Deterministic Memory Use

Why avoid dynamic allocation in a real-time loop?

Because memory allocation time can vary.

Instead, real-time systems often allocate required buffers in advance.

For example, preallocate:

$$
q_d[6]
$$

$$
q[6]
$$

$$
\tau[6]
$$

and trajectory buffers before enabling the servo.

This improves timing predictability.

---

# 48–54 min — Multi-Thread Software Architecture

A robot controller may use separate threads.

For example:

### Servo thread

Highest priority.

### Communication thread

Handles high-level commands.

### Planner thread

Computes future paths.

### Logging thread

Writes data to storage.

The servo thread should not wait for these lower-priority threads.

Data exchange may use:

- lock-free buffers;
- double buffering;
- real-time-safe queues.

This prevents priority inversion and timing problems.

---

# 54–60 min — Double Buffering

Suppose the planner generates a new trajectory.

We do not want it to modify the trajectory data while the servo thread is reading it.

One solution is double buffering.

Buffer A is active.

Buffer B is updated.

When B is complete, the system atomically swaps:

$$
A\leftrightarrow B
$$

This ensures the servo always reads a complete, consistent trajectory.

---

# 60–66 min — Robot State Machine

A practical robot controller requires a state machine.

Possible states are:

$$
\boxed{
\text{OFF}
}
$$

$$
\boxed{
\text{INITIALIZING}
}
$$

$$
\boxed{
\text{READY}
}
$$

$$
\boxed{
\text{SERVO ON}
}
$$

$$
\boxed{
\text{RUNNING}
}
$$

$$
\boxed{
\text{PAUSED}
}
$$

$$
\boxed{
\text{FAULT}
}
$$

$$
\boxed{
\text{EMERGENCY STOP}
}
$$

Each transition must have defined conditions.

This avoids ambiguous robot behavior.

---

# 66–72 min — Startup State Logic

A typical startup may be:

$$
\text{OFF}
\rightarrow
\text{INITIALIZING}
$$

During initialization, verify:

- network communication;
- encoder validity;
- safety system;
- drive status;
- calibration data.

Then:

$$
\text{INITIALIZING}
\rightarrow
\text{READY}
$$

Only after all checks pass.

Then the operator may enable servo power:

$$
\text{READY}
\rightarrow
\text{SERVO ON}
$$

This staged process is much safer than enabling motors immediately at startup.

---

# 72–78 min — Motion Command State

Suppose the robot is in:

$$
\text{SERVO ON}
$$

but not moving.

A valid trajectory command changes the state to:

$$
\text{RUNNING}
$$

The controller now executes the trajectory.

If the trajectory finishes:

$$
\text{RUNNING}
\rightarrow
\text{SERVO ON}
$$

If a fault occurs:

$$
\text{RUNNING}
\rightarrow
\text{FAULT}
$$

State transitions should be explicit and testable.

---

# 78–84 min — Trajectory Queue

A robot rarely receives only one position command.

Instead, high-level software may send a sequence of motion segments.

The controller keeps them in a trajectory queue.

For example:

$$
P_1\rightarrow P_2\rightarrow P_3\rightarrow P_4
$$

Each segment includes:

- target pose;
- velocity;
- acceleration;
- blending parameters.

The real-time interpolator converts these into commands at every servo cycle.

---

# 84–90 min — Trajectory Interpolation

Suppose a cubic trajectory is:

$$
q(t)=a_0+a_1t+a_2t^2+a_3t^3
$$

At each servo cycle:

$$
t=t_k
$$

we calculate:

$$
q_d(t_k)
$$

$$
\dot q_d(t_k)
$$

and possibly:

$$
\ddot q_d(t_k)
$$

These values become control references.

The trajectory coefficients may be calculated before execution to reduce real-time computational load.

---

# 90–96 min — Interpolation Resolution

Suppose the trajectory planner updates every:

$$
10\text{ ms}
$$

but the servo loop runs every:

$$
1\text{ ms}
$$

The servo controller still needs a reference every 1 ms.

Therefore the interpolator generates intermediate values between high-level trajectory points.

This is why motion planning and servo control often operate at different frequencies.

---

# 96–102 min — Joint-Space Interpolation

For joint-space motion:

$$
q_d(t)
=
\begin{bmatrix}
q_{1d}(t)\\
q_{2d}(t)\\
\vdots\\
q_{nd}(t)
\end{bmatrix}
$$

Each joint trajectory must be synchronized.

All joints should reach their final values at the same time:

$$
q_i(T)=q_{i,f}
$$

This is straightforward to execute in the servo loop.

However, the resulting Cartesian path may not be straight.

---

# 102–108 min — Cartesian Interpolation

For Cartesian motion, we interpolate:

$$
p_d(t)
$$

and:

$$
R_d(t)
$$

Then solve inverse kinematics:

$$
q_d(t)=f^{-1}(p_d,R_d)
$$

This may be computationally more demanding.

The software must also handle:

- multiple IK solutions;
- singularities;
- joint limits.

Therefore IK solution continuity is crucial.

---

# 108–114 min — IK Branch Continuity

Suppose two IK solutions exist:

$$
q^{(1)}
$$

and:

$$
q^{(2)}
$$

If the software suddenly switches branches between consecutive cycles, the joints may jump dramatically.

So the implementation should choose the solution closest to the previous configuration.

For example, minimize:

$$
\boxed{
J=
\|q_{\text{candidate}}-q_{\text{previous}}\|_W
}
$$

subject to constraints.

This helps maintain continuous motion.

---

# 114–120 min — Joint Angle Wrapping

Revolute joints can create another implementation problem.

Suppose:

$$
q_1=179^\circ
$$

and target is:

$$
q_2=-179^\circ
$$

Naively, the difference is:

$$
-358^\circ
$$

But the physically short motion is only:

$$
2^\circ
$$

So angle difference should use wrapping:

$$
\boxed{
\Delta q
=
\operatorname{atan2}
(\sin(q_2-q_1),\cos(q_2-q_1))
}
$$

when the joint permits continuous rotation.

This avoids unnecessarily long motion.

---

# 120–126 min — Coordinate Frame Database

A practical robot controller should manage coordinate frames explicitly.

Typical frames include:

$$
\{W\}
$$

world frame,

$$
\{B\}
$$

base frame,

$$
\{F\}
$$

flange frame,

$$
\{T\}
$$

tool frame,

$$
\{U\}
$$

user/workpiece frame.

The controller should store transformations such as:

$$
{}^WT_B
$$

$$
{}^FT_T
$$

$$
{}^WT_U
$$

Incorrect frame management is one of the most common sources of robot-programming errors.

---

# 126–132 min — Tool Transformation

Suppose forward kinematics gives the flange:

$$
{}^BT_F(q)
$$

The TCP is offset from the flange by:

$$
{}^FT_T
$$

Therefore:

$$
\boxed{
{}^BT_T
=
{}^BT_F(q)
{}^FT_T
}
$$

If the tool length is 300 mm but entered as 250 mm, the tool trajectory will be wrong even if every joint servo is perfect.

This is why calibration matters.

---

# 132–138 min — Workpiece Frame

Suppose a machining fixture is located by:

$$
{}^BT_U
$$

The desired path is programmed in workpiece coordinates:

$$
{}^UT_T
$$

Then:

$$
\boxed{
{}^BT_T
=
{}^BT_U
{}^UT_T
}
$$

This allows the same program to be reused when the fixture position changes.

Only:

$$
{}^BT_U
$$

needs to be recalibrated.

This is a major practical advantage.

---

# 138–144 min — Joint Zero Calibration

Let us now study calibration systematically.

Suppose encoder reading is:

$$
q_m
$$

but true joint angle is:

$$
q=q_m-\delta
$$

where:

$$
\delta
$$

is joint-zero offset.

For an $n$-joint robot:

$$
\boxed{
q_i=q_{m,i}-\delta_i
}
$$

If $\delta_i$ is wrong, every kinematic calculation becomes wrong.

Joint-zero calibration is therefore one of the first commissioning tasks.

---

# 144–150 min — Zero Calibration Methods

Possible methods include:

- mechanical alignment marks;
- precision fixture;
- dial indicator;
- external measurement system;
- calibration master.

For example, the robot may be placed in a known mechanical reference posture.

Then the measured encoder values are stored as offsets.

The better the reference fixture, the better the absolute robot accuracy.

---

# 150–156 min — TCP Calibration

Now suppose the exact tool center point relative to the flange is unknown.

Let unknown TCP position in flange coordinates be:

$$
p_T^F
$$

Touch the same fixed physical point using several different flange orientations.

For pose $k$:

$$
p_P^B
=
R_F^{B(k)}p_T^F
+
p_F^{B(k)}
$$

The physical point:

$$
p_P^B
$$

is constant.

With several measurements, we solve for:

$$
p_T^F
$$

and the fixed point simultaneously.

This is a standard TCP calibration principle.

---

# 156–162 min — Why Multiple Orientations Are Needed

If we use only one pose, tool offset and fixed-point position cannot be separated uniquely.

By rotating the flange while keeping the tool tip at the same physical point, we generate multiple independent equations.

With enough geometrically diverse poses, the unknown TCP position can be estimated using least squares.

More pose diversity improves conditioning.

---

# 162–168 min — Base Frame Calibration

Suppose we want to identify a workpiece or robot base frame.

Three non-collinear points can define a coordinate frame.

For example:

- point $P_0$: origin;
- point $P_x$: positive x direction;
- point $P_y$: defines xy plane.

Define:

$$
\hat x
=
\frac{P_x-P_0}
{\|P_x-P_0\|}
$$

Then:

$$
v_y=P_y-P_0
$$

and remove the x component:

$$
v_y^\perp
=
v_y-(v_y^T\hat x)\hat x
$$

Normalize:

$$
\hat y
=
\frac{v_y^\perp}
{\|v_y^\perp\|}
$$

Then:

$$
\hat z=\hat x\times\hat y
$$

This constructs the frame orientation.

---

# 168–174 min — Calibration with More Than Three Points

Three points give a frame exactly, but measurements contain noise.

If many reference points are available, we can solve a best-fit rigid transformation.

Suppose measured robot points are:

$$
p_i
$$

and known reference points are:

$$
r_i
$$

We seek:

$$
R,\quad t
$$

minimizing:

$$
\boxed{
J(R,t)
=
\sum_i
\|Rp_i+t-r_i\|^2
}
$$

subject to:

$$
R\in SO(3)
$$

This is a standard rigid registration problem.

---

# 174–180 min — Geometric Robot Calibration

Nominal kinematic parameters are never exact.

For a DH model, parameters may be:

$$
a_i,\quad d_i,\quad \alpha_i,\quad \theta_{0i}
$$

Actual parameters are:

$$
a_i+\Delta a_i
$$

$$
d_i+\Delta d_i
$$

$$
\alpha_i+\Delta\alpha_i
$$

$$
\theta_{0i}+\Delta\theta_i
$$

Geometric calibration estimates these corrections.

---

# 180–186 min — Calibration Error Model

Suppose measured tool pose error is:

$$
\Delta x
$$

Small parameter errors satisfy approximately:

$$
\boxed{
\Delta x
=
J_p\Delta p
}
$$

where:

- $J_p$: parameter Jacobian;
- $\Delta p$: kinematic parameter corrections.

Collect many measurements:

$$
\Delta X
=
A\Delta p
$$

Then a least-squares correction is:

$$
\boxed{
\Delta\hat p
=
(A^TA)^{-1}A^T\Delta X
}
$$

assuming sufficient rank.

This is the basic mathematical idea of geometric calibration.

---

# 186–192 min — Why Calibration Pose Selection Matters

Suppose all calibration measurements are made in almost the same configuration.

Then the parameter matrix $A$ may be poorly conditioned.

Some parameter combinations cannot be identified well.

So calibration poses should cover the workspace and excite different geometric sensitivities.

This is similar to persistent excitation in adaptive control.

Good data geometry matters.

---

# 192–198 min — Absolute Accuracy vs Repeatability Revisited

Calibration improves primarily absolute accuracy.

Suppose robot repeatability is:

$$
\pm0.05\text{ mm}
$$

but absolute error is:

$$
2\text{ mm}
$$

Calibration may reduce the systematic model error significantly.

But if the robot has mechanical backlash causing random repeatability error, geometric calibration cannot fully remove that.

So calibration corrects systematic errors better than random mechanical errors.

---

# 198–204 min — Force Sensor Calibration

A force sensor may output raw voltage:

$$
v
$$

The calibrated wrench is:

$$
\boxed{
w=C(v-v_0)
}
$$

where:

- $C$: calibration matrix;
- $v_0$: zero offset.

For a six-axis sensor, $C$ can include cross-axis compensation.

After installation, tool gravity must also be accounted for.

---

# 204–210 min — Tool Mass and Center of Gravity Calibration

Suppose the tool mass is:

$$
m_t
$$

and its center of mass relative to the sensor is:

$$
r_c
$$

Gravity force is:

$$
F_g=R^T
\begin{bmatrix}
0\\0\\-m_tg
\end{bmatrix}
$$

The gravity moment is:

$$
\boxed{
M_g=r_c\times F_g
}
$$

These terms should be subtracted from sensor measurements to estimate true external contact wrench.

---

# 210–216 min — Velocity Estimation

Encoders measure position.

But control often requires velocity.

A simple estimate is:

$$
\dot q_k
=
\frac{q_k-q_{k-1}}{T_s}
$$

This is easy but noisy.

A filtered estimate may be:

$$
\boxed{
\dot q_f(k)
=
\alpha\dot q_f(k-1)
+
(1-\alpha)
\frac{q_k-q_{k-1}}{T_s}
}
$$

where:

$$
0<\alpha<1
$$

Higher $\alpha$ gives stronger filtering but more delay.

---

# 216–222 min — State Observer

A more advanced method uses an observer.

For a simplified system:

$$
\dot x=Ax+Bu
$$

$$
y=Cx
$$

an observer is:

$$
\boxed{
\dot{\hat x}
=
A\hat x+Bu+L(y-C\hat x)
}
$$

The observer estimates unmeasured states such as velocity.

This can be more robust than raw numerical differentiation.

---

# 222–228 min — Safety Checks Inside the Servo Loop

Every cycle should verify key constraints.

For example:

$$
q_{\min}\le q\le q_{\max}
$$

$$
|\dot q_i|\le \dot q_{i,\max}
$$

$$
|\tau_i|\le\tau_{i,\max}
$$

We may also monitor:

$$
|q_{d,i}-q_i|
\le
e_{i,\max}
$$

If any constraint is violated, the system enters a fault state.

This supervision must run reliably.

---

# 228–234 min — Trajectory Feasibility Check

Before execution, the controller should validate the trajectory.

Check:

$$
q_i(t)
$$

for position limits,

$$
\dot q_i(t)
$$

for velocity limits,

$$
\ddot q_i(t)
$$

for acceleration limits.

If a dynamic model is available, also check:

$$
\tau_i(t)
$$

This prevents many faults before motion begins.

---

# 234–240 min — Collision Checking

For advanced robots, the trajectory may also be checked for:

- self-collision;
- environment collision.

At each sampled trajectory point:

$$
q(t_k)
$$

the collision model checks the robot geometry.

But the step must be fine enough that collisions are not skipped between samples.

Continuous collision checking is more robust for high-speed motion.

---

# 240–246 min — Online Collision Monitoring

During real execution, actual motion may differ from the planned motion.

So some systems also monitor:

- external torque;
- unexpected force;
- proximity sensors.

If measured external torque:

$$
\|\tau_{\text{ext}}\|
$$

exceeds a threshold, the controller may stop or enter compliant mode.

This provides an additional layer beyond geometric planning.

---

# 246–252 min — Fault Classification

Faults can be classified as:

### Recoverable

Examples:

- temporary communication timeout;
- minor trajectory limit violation.

### Non-recoverable without intervention

Examples:

- encoder failure;
- drive overtemperature;
- safety circuit trip.

The software should know which faults can be reset automatically and which require operator inspection.

---

# 252–258 min — Controlled Stop vs Immediate Stop

Not every fault should produce the same response.

A controlled stop may:

1. reduce commanded speed;
2. decelerate;
3. reach zero velocity;
4. engage brakes.

An immediate torque-off may be necessary for some severe faults.

But for a gravity-loaded axis, torque-off without brake coordination may be unsafe.

So fault response must consider mechanism dynamics.

---

# 258–264 min — Recovery from Fault

After a recoverable fault:

1. clear the fault source;
2. verify sensor validity;
3. confirm joint positions;
4. restore servo state;
5. reinitialize trajectory;
6. resume safely.

The robot should never simply continue from an unknown motion state.

Position and controller state must be synchronized first.

---

# 264–270 min — Logging Architecture

A good robot logs data continuously.

Useful signals include:

$$
q_d,\quad q
$$

$$
\dot q_d,\quad \dot q
$$

$$
\tau_d,\quad i
$$

$$
F
$$

$$
\text{fault status}
$$

$$
\text{network timing}
$$

These data help with:

- tuning;
- diagnosis;
- validation.

---

# 270–276 min — Ring Buffer Logging

Writing files directly from the servo loop is dangerous.

Instead, use a memory ring buffer.

The real-time loop writes data quickly into memory.

A lower-priority logging thread writes the buffer to disk.

This protects servo timing.

---

# 276–282 min — Timestamp Accuracy

Each logged sample should include a timestamp.

Without accurate timing, correlation among signals is difficult.

For example, if torque and position data come from different clocks, phase relationships may appear incorrect.

Synchronized timestamps are essential for dynamic analysis.

---

# 282–288 min — Commissioning Phase 1: Static Inspection

Before applying power:

- inspect wiring;
- inspect mechanical assembly;
- verify fasteners;
- verify lubrication;
- check cable routing;
- verify brake wiring;
- verify safety circuit.

This phase catches basic problems before they become dynamic faults.

---

# 288–294 min — Commissioning Phase 2: Power-On Without Motion

Apply control power but keep servo torque disabled.

Verify:

- controller boots correctly;
- drive communication works;
- encoders provide sensible positions;
- emergency stop works;
- safety status is valid.

No motion should occur yet.

---

# 294–300 min — Commissioning Phase 3: Single-Axis Low-Energy Motion

Enable one axis at a time.

Command very small motion.

Verify:

- direction;
- encoder sign;
- current response;
- brake release;
- limit-switch behavior.

This is the stage where feedback sign errors should be discovered.

Never test this initially at full torque.

---

# 300–306 min — Commissioning Phase 4: Servo Tuning

Tune each axis.

Start with:

- low gains;
- low speed.

Increase gradually.

Observe:

- rise time;
- overshoot;
- vibration;
- following error.

Repeat at different joint configurations because inertia varies.

---

# 306–312 min — Commissioning Phase 5: Kinematic Validation

After each joint works individually, test multi-axis kinematics.

Choose known joint configuration:

$$
q
$$

Compute predicted tool pose:

$$
T=f(q)
$$

Measure actual tool pose externally if possible.

Large discrepancies may indicate:

- wrong joint sign;
- wrong zero offset;
- wrong link parameter;
- wrong frame definition.

---

# 312–318 min — Commissioning Phase 6: Cartesian Motion

Now command slow Cartesian motions.

Examples:

- move +100 mm in X;
- move +100 mm in Y;
- move +100 mm in Z.

Verify actual direction.

This is an excellent test of:

- frame definitions;
- IK;
- Jacobian;
- tool calibration.

---

# 318–324 min — Commissioning Phase 7: Dynamic Motion

Gradually increase:

- speed;
- acceleration;
- payload.

Monitor:

$$
e=q_d-q
$$

and:

$$
\tau
$$

Look for:

- saturation;
- resonance;
- thermal problems.

High-speed commissioning should be the final stage, not the first.

---

# 324–330 min — Commissioning Phase 8: Task Validation

Finally run the real application.

For example:

- pick-and-place;
- welding;
- polishing;
- assembly.

Validate not only robot motion but the process result.

For a welding robot, tool-position accuracy is not enough if weld quality is poor.

Application performance is the final criterion.

---

# 330–336 min — Calibration Verification

After calibration, do not assume it is correct.

Use independent verification points not used in calibration.

Suppose calibration uses points:

$$
P_1,\ldots,P_{20}
$$

Then validate on:

$$
P_{21},\ldots,P_{30}
$$

This avoids overfitting the calibration model to measurement noise.

---

# 336–342 min — Statistical Error Evaluation

Suppose Cartesian position errors are:

$$
e_1,e_2,\ldots,e_N
$$

Compute mean error:

$$
\bar e
=
\frac{1}{N}\sum_i e_i
$$

RMS error:

$$
\boxed{
e_{\text{RMS}}
=
\sqrt{
\frac{1}{N}
\sum_i
\|e_i\|^2
}
}
$$

and maximum error:

$$
\boxed{
e_{\max}
=
\max_i\|e_i\|
}
$$

This gives objective calibration-quality metrics.

---

# 342–348 min — Repeatability Test

Command the same pose repeatedly.

Let measured positions be:

$$
p_1,p_2,\ldots,p_N
$$

Mean position:

$$
\bar p
=
\frac{1}{N}
\sum_i p_i
$$

Repeatability can be characterized by dispersion around:

$$
\bar p
$$

This helps distinguish random mechanical variation from systematic calibration error.

---

# 348–354 min — Thermal Drift Calibration

Robot geometry changes with temperature.

Link length approximately changes according to:

$$
\Delta L
=
\alpha L\Delta T
$$

where:

- $\alpha$: thermal expansion coefficient.

For precision robots, thermal effects can become significant.

Possible solutions include:

- warm-up procedure;
- temperature compensation;
- thermal calibration.

---

# 354–360 min — Payload Calibration

The controller may require payload parameters:

$$
m_p
$$

$$
r_c
$$

$$
I_p
$$

These affect:

- gravity compensation;
- dynamic torque prediction.

Some robots can estimate payload by moving through predefined identification motions.

Correct payload configuration improves control performance.

---

# 360–366 min — Controller Parameter Management

Robot software should store configuration parameters such as:

- joint offsets;
- motor constants;
- gear ratios;
- PID gains;
- tool frames;
- payload data.

These should be version-controlled.

If a technician changes one value, the system should record:

- what changed;
- when;
- by whom.

Configuration mistakes can be just as serious as software bugs.

---

# 366–372 min — Software Version Management

The system may contain firmware in:

- servo drives;
- controller;
- safety PLC;
- sensors.

Version incompatibility can cause subtle problems.

Therefore commissioning records should include all relevant firmware and software versions.

This is part of production-grade engineering.

---

# 372–378 min — Simulation Before Execution

Before executing a new robot program, simulate:

- joint limits;
- collision;
- singularity;
- cycle time.

Simulation cannot replace real testing, but it can catch many mistakes safely.

This is especially useful for complex workcells.

---

# 378–384 min — Digital Twin for Commissioning

A digital twin may use the same:

- geometry;
- kinematics;
- control interfaces

as the physical robot.

Before deployment, software is tested virtually.

After deployment, measured robot data can be compared with the twin.

Large discrepancies may reveal:

- payload changes;
- mechanical wear;
- calibration drift.

---

# 384–390 min — Hardware-in-the-Loop

Hardware-in-the-loop goes further.

The real robot controller communicates with a simulated robot plant.

This lets engineers test:

- fault logic;
- control software;
- network timing.

without risking physical equipment.

It is especially valuable before first motion of a large robot.

---

# 390–396 min — Unit Tests

Robot software should include unit tests.

Examples:

### Rotation test

Verify:

$$
R^TR\approx I
$$

and:

$$
\det R\approx1
$$

### Transformation inverse

Verify:

$$
TT^{-1}\approx I
$$

### FK consistency

Known joint poses should produce known Cartesian poses.

### Jacobian test

Compare analytical Jacobian with numerical differentiation.

These tests catch mathematical implementation errors early.

---

# 396–402 min — Numerical Jacobian Check

For joint $i$:

$$
J_i
\approx
\frac{
f(q+\epsilon e_i)-f(q)
}{
\epsilon
}
$$

for small $\epsilon$.

Compare this numerical result with the analytical Jacobian column.

If the difference is large, likely causes include:

- wrong frame;
- wrong DH convention;
- sign error.

This is one of the most useful robotics software tests.

---

# 402–408 min — IK Verification

For an IK solution $q^*$, verify:

$$
\boxed{
f(q^*)\approx x_d
}
$$

Never trust an IK result simply because the solver returned success.

Also verify:

- joint limits;
- collision;
- singularity margin.

A mathematically valid IK solution may still be unusable physically.

---

# 408–414 min — Dynamic Model Test

For a static posture:

$$
\dot q=0
$$

$$
\ddot q=0
$$

Then:

$$
\boxed{
\tau=g(q)
}
$$

Compare predicted gravity torque against measured holding torque.

Then perform slow motion to test friction.

Finally perform dynamic trajectories to validate inertia and coupling terms.

This staged model validation is much easier than testing everything simultaneously.

---

# 414–420 min — Acceptance Criteria

Before a robot is accepted, define measurable criteria.

For example:

- repeatability;
- absolute accuracy;
- maximum payload;
- cycle time;
- maximum tracking error;
- maximum temperature;
- fault recovery behavior.

Without quantitative acceptance criteria, commissioning can become subjective.

---

# 420–426 min — Example Acceptance Matrix

A project may specify:

$$
e_{\text{RMS}}<0.2\text{ mm}
$$

$$
e_{\max}<0.5\text{ mm}
$$

$$
T_{\text{cycle}}<8\text{ s}
$$

$$
T_{\text{motor}}<T_{\max}
$$

and zero safety faults during a defined endurance test.

These values are application-specific, but the concept is universal.

---

# 426–432 min — Endurance Validation

After performance tuning, run the robot repeatedly.

Monitor:

- temperature;
- communication errors;
- tracking error;
- vibration;
- cable condition.

Some faults appear only after:

- hours;
- thousands of cycles.

Therefore commissioning must include endurance, not just demonstration.

---

# 432–438 min — Preventive Diagnostics

A production robot can monitor changes over time.

For example:

$$
\tau_{\text{friction}}
$$

may gradually increase.

Motor temperature may rise.

Following error may slowly worsen.

These trends can indicate:

- bearing wear;
- lubrication deterioration;
- gearbox damage.

So diagnostics can support predictive maintenance.

---

# 438–444 min — Calibration Drift Detection

Suppose a reference calibration point is checked regularly.

If measured error grows from:

$$
0.2\text{ mm}
$$

to:

$$
1.5\text{ mm}
$$

the system may require recalibration or mechanical inspection.

Periodic verification prevents silent degradation of robot accuracy.

---

# 444–450 min — Backup and Restore

Calibration and configuration data should be backed up.

Important files include:

- encoder offsets;
- TCPs;
- user frames;
- drive parameters;
- safety configuration.

If a controller fails and no backup exists, recovering the robot can be difficult.

Backup strategy is an important but often overlooked implementation detail.

---

# 450–456 min — Common Software Mistakes

Let us review common failures.

### Mistake 1: putting slow operations inside the real-time loop

This creates jitter.

### Mistake 2: not separating planning and servo execution

A slow planner can interrupt control.

### Mistake 3: changing trajectory buffers while they are being used

This causes inconsistent commands.

### Mistake 4: switching IK branches unexpectedly

This can create large joint jumps.

### Mistake 5: poor angle wrapping

This can cause unnecessary long rotations.

---

# 456–462 min — More Common Mistakes

### Mistake 6: mixing coordinate frames

One of the most common robotics errors.

### Mistake 7: using incorrect TCP data

Cartesian motion becomes wrong.

### Mistake 8: trusting calibration without validation

Independent verification is necessary.

### Mistake 9: failing to record configuration changes

Later troubleshooting becomes difficult.

### Mistake 10: allowing automatic fault recovery from an unknown physical state

The system should re-establish a known safe state first.

---

# 462–468 min — Complete Commissioning Workflow

A complete commissioning procedure can be summarized as:

$$
\boxed{
\text{Inspect}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Power On}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Validate Sensors}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Single-Axis Motion}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Servo Tune}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Calibrate}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Validate Kinematics}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Run Multi-Axis Motion}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Validate Application}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Endurance Test}
}
$$

This sequence reduces risk and simplifies debugging.

---

# 468–474 min — Complete Robot Software Architecture

Let us summarize the full software structure.

At the top:

$$
\boxed{
\text{User / Task Interface}
}
$$

then:

$$
\boxed{
\text{Task Planner}
}
$$

then:

$$
\boxed{
\text{Path Planner}
}
$$

then:

$$
\boxed{
\text{Trajectory Generator}
}
$$

then:

$$
\boxed{
\text{Kinematics / Dynamics}
}
$$

then:

$$
\boxed{
\text{Real-Time Servo Controller}
}
$$

then:

$$
\boxed{
\text{Hardware Interface}
}
$$

Underneath all of these, we have:

$$
\boxed{
\text{Safety}
+
\text{Diagnostics}
+
\text{Logging}
+
\text{Configuration}
}
$$

This is the complete software-side architecture.

---

# 474–480 min — Main Mathematical Relationships in Implementation

Let us collect the equations most important for implementation.

Joint calibration:

$$
\boxed{
q_i=q_{m,i}-\delta_i
}
$$

Tool transformation:

$$
\boxed{
{}^BT_T
=
{}^BT_F
{}^FT_T
}
$$

Workspace transformation:

$$
\boxed{
{}^BT_T
=
{}^BT_U
{}^UT_T
}
$$

Velocity estimation:

$$
\boxed{
\dot q_k
\approx
\frac{q_k-q_{k-1}}{T_s}
}
$$

Following error:

$$
\boxed{
e=q_d-q
}
$$

Calibration least squares:

$$
\boxed{
\Delta\hat p
=
(A^TA)^{-1}A^T\Delta X
}
$$

These equations connect theory directly to implementation.

---

# 480–486 min — Final Engineering Perspective

The central lesson of today's lecture is this:

A robot can have:

- excellent mechanics;
- excellent motors;
- mathematically correct kinematics;
- sophisticated control.

But if software architecture, calibration, timing, or commissioning is poor, the robot can still perform badly.

Therefore:

$$
\boxed{
\text{Robot Performance}
=
\text{Hardware Quality}
\times
\text{Software Quality}
\times
\text{Calibration Quality}
\times
\text{Integration Quality}
}
$$

I use multiplication conceptually here because if any one factor is very poor, overall system quality collapses.

---

# 486–492 min — Review Questions

Please review the following questions:

1. Why should robot software be layered?
2. What functions belong in the hard real-time loop?
3. Why should file writing not occur in the servo loop?
4. What is a servo overrun?
5. Why is dynamic memory allocation undesirable in hard real-time code?
6. What is double buffering?
7. What is the purpose of a robot state machine?
8. Why should startup and shutdown transitions be explicit?
9. What is a trajectory queue?
10. What does an interpolator do?
11. Why can IK branch switching be dangerous?
12. Why is joint-angle wrapping important?
13. What coordinate frames should a robot controller manage?
14. What is TCP calibration?
15. Why are several orientations used in TCP calibration?
16. How is a workpiece frame constructed from measured points?
17. What is geometric robot calibration?
18. What is the parameter Jacobian?
19. Why should calibration poses be diverse?
20. What is the difference between accuracy and repeatability?
21. How is force-sensor gravity compensation performed?
22. Why is numerical velocity estimation noisy?
23. What is a state observer?
24. What constraints should be checked inside the servo loop?
25. Why should trajectory feasibility be checked before execution?
26. What is the difference between a controlled stop and immediate torque-off?
27. Why should recovery not resume from an unknown state?
28. What data should be logged during commissioning?
29. Why are timestamps important?
30. What is a ring buffer?
31. What are the main phases of commissioning?
32. Why should Cartesian motion be tested only after individual joints are validated?
33. How can an analytical Jacobian be verified numerically?
34. How can the gravity model be validated experimentally?
35. Why should calibration be verified on independent test points?
36. What is calibration drift?
37. Why are backups of calibration data important?
38. What acceptance criteria should be defined before commissioning begins?
39. Why is endurance testing necessary?
40. How does software architecture influence final robot performance?

The next section is **6-4. Robot Safety, Reliability, Diagnostics, and Maintenance**, where we can go deeper into functional safety architecture, emergency and protective stops, safety monitoring, fault-tolerant design, reliability engineering, predictive maintenance, condition monitoring, and lifecycle management of a robotic system.

## Prompt:
9/26/2026, 3:54:03 AM

next question, in more detail.

## Response:
9/26/2026, 3:54:08 AM

# Section 6-4. Robot Safety, Reliability, Diagnostics, and Maintenance

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous section, we studied robot software, calibration, real-time control, and commissioning.

Today, we move to another critical part of real robot engineering:

# Safety, Reliability, Diagnostics, and Maintenance

A robot is not successful merely because it can move accurately.

A production robot must also:

- move safely;
- detect faults;
- fail in a controlled way;
- operate reliably for long periods;
- provide useful diagnostic information;
- be maintainable throughout its service life.

The central engineering idea is:

$$
\boxed{
\text{Robot Quality}
=
\text{Performance}
+
\text{Safety}
+
\text{Reliability}
+
\text{Maintainability}
}
$$

If any one of these is ignored, the system can become impractical or unsafe.

Today, we will discuss:

1. robot hazards;
2. risk reduction;
3. emergency and protective stops;
4. safety architecture;
5. redundant monitoring;
6. safe motion limits;
7. fault detection;
8. diagnostics;
9. reliability engineering;
10. condition monitoring;
11. preventive and predictive maintenance;
12. lifecycle management.

---

# 0–6 min — Learning Objectives

By the end of today's lecture, you should be able to explain:

1. the difference between safety and reliability;
2. the concept of hazard and risk;
3. layered risk reduction;
4. the difference between normal stop, protective stop, and emergency stop;
5. fail-safe design;
6. redundancy and diversity;
7. safe torque disable concepts;
8. safe-speed and safe-position monitoring;
9. diagnostic coverage;
10. fault detection and fault isolation;
11. reliability measures such as MTBF and availability;
12. preventive, corrective, and predictive maintenance;
13. vibration and temperature condition monitoring;
14. gearbox and bearing fault indicators;
15. lifecycle documentation.

---

# 6–12 min — Safety Is Not the Same as Reliability

Let us begin by separating two concepts.

## Reliability

Reliability asks:

> Will the robot continue to perform its intended function without failure?

## Safety

Safety asks:

> If something goes wrong, will people and equipment remain protected from unacceptable harm?

A robot can be highly reliable but still unsafe.

For example, a robot may repeat a dangerous motion perfectly every time.

Similarly, a system can be relatively unreliable but designed to fail safely.

Therefore:

$$
\boxed{
\text{Reliability}
\neq
\text{Safety}
}
$$

But they are related.

Poor reliability can create more opportunities for hazardous failures.

---

# 12–18 min — Hazard and Risk

A **hazard** is a potential source of harm.

Examples in robotics include:

- crushing;
- trapping;
- impact;
- electrical shock;
- unexpected motion;
- dropped payload;
- sharp tool;
- hot surface.

Risk depends on both:

- probability of harm;
- severity of harm.

Conceptually:

$$
\boxed{
\text{Risk}
\sim
\text{Probability}
\times
\text{Severity}
}
$$

This is not necessarily a strict numerical formula in every assessment, but it is a useful engineering model.

---

# 18–24 min — Typical Robot Hazards

Consider a six-axis industrial arm.

Possible hazards include:

### Impact

The moving robot strikes a person.

### Crushing

A person is trapped between robot and fixture.

### Shearing

Two moving structures create a shear point.

### Dropped load

The gripper loses the workpiece.

### Uncontrolled axis motion

A brake, encoder, or servo fault causes unexpected movement.

### Electrical hazard

High-voltage servo power creates shock risk.

### Process hazard

Welding, laser cutting, grinding, or hot tooling adds additional risks.

Safety analysis must consider the entire robotic cell, not just the robot arm.

---

# 24–30 min — Risk Reduction Hierarchy

A good safety strategy uses layers.

A common conceptual hierarchy is:

$$
\boxed{
\text{Eliminate Hazard by Design}
}
$$

then:

$$
\boxed{
\text{Reduce Hazard Mechanically}
}
$$

then:

$$
\boxed{
\text{Protective Systems}
}
$$

then:

$$
\boxed{
\text{Warnings and Procedures}
}
$$

For example, instead of relying only on warning signs, redesign a pinch point so a person cannot physically enter it.

Engineering controls are generally stronger than procedural controls.

---

# 30–36 min — Inherently Safer Design

Suppose a robot can accomplish a task with either:

- 500 kg moving mass;
- 100 kg moving mass.

If both can meet the application requirement, the lighter design can reduce kinetic energy.

Kinetic energy is:

$$
\boxed{
E_k=\frac{1}{2}mv^2
}
$$

Reducing mass or speed reduces potential impact energy.

Similarly, counterbalances can reduce gravity-related hazards.

So safety begins at mechanical design, not after the robot is built.

---

# 36–42 min — Layers of Safety

A robot cell may have multiple safety layers.

For example:

1. physical guarding;
2. access doors;
3. interlocks;
4. safety scanner;
5. safe-speed monitoring;
6. emergency stop;
7. mechanical brakes.

If one layer fails, others may still reduce risk.

This is called **defense in depth**.

A single protective device should not necessarily be assumed to solve every safety problem.

---

# 42–48 min — Normal Stop

A normal stop is part of ordinary operation.

For example:

$$
\dot q_d(t)\rightarrow0
$$

through a planned deceleration profile.

The trajectory controller reduces speed smoothly.

Then:

$$
\dot q=0
$$

The servo can remain active.

This is not necessarily a safety stop.

It is simply normal motion termination.

---

# 48–54 min — Protective Stop

A protective stop is triggered by a safety-related event.

For example:

- guard door opens;
- safety scanner detects entry;
- safe speed is exceeded.

The robot is brought to a safe condition.

Depending on architecture, the system may use controlled deceleration before torque is removed or restricted.

The key idea is:

$$
\boxed{
\text{Protective Stop}
=
\text{Safety Reaction to Detected Hazard}
}
$$

This differs from ordinary motion completion.

---

# 54–60 min — Emergency Stop

An emergency stop is intended for emergency intervention.

It should be:

- clearly identifiable;
- readily accessible;
- capable of initiating an appropriate safe reaction.

One important principle is:

$$
\boxed{
\text{Emergency Stop}
\neq
\text{Normal Stop Button}
}
$$

It is not intended as the routine way to stop production.

It is an emergency function.

---

# 60–66 min — Why Immediate Torque Removal Is Not Always Safe

Students sometimes assume that safety always means:

$$
\tau=0
$$

immediately.

But consider a vertical robot arm holding a heavy load.

If torque is removed before the brake engages, gravity may cause motion.

So the safer sequence may require:

1. controlled deceleration;
2. zero-speed verification;
3. brake engagement;
4. torque disable.

The appropriate reaction depends on mechanical structure.

This is why safety requires system-level reasoning.

---

# 66–72 min — Safe Torque Disable Concept

A safety-rated torque-disable function prevents the drive from generating motor torque through the normal power stage.

Conceptually:

$$
\boxed{
\tau_m\rightarrow0
}
$$

through a safety channel.

This is more robust than simply commanding:

$$
q_d=q
$$

or:

$$
\dot q_d=0
$$

because those commands still rely on normal control software.

The safety function should remain effective even if application software fails.

---

# 72–78 min — Safe Brake Control

For gravity-loaded axes, brake control can itself become safety-critical.

A safe brake sequence may monitor:

- brake command;
- brake feedback;
- motor torque;
- axis velocity.

If the brake does not engage when commanded, the controller should detect the fault.

So a brake is not just a passive mechanical component.

Its control and diagnostics matter.

---

# 78–84 min — Safe Speed Monitoring

During manual teaching or maintenance, the robot may be allowed to move only below a specified speed.

The safety system monitors:

$$
|\dot q_i|
$$

and possibly Cartesian velocity:

$$
\|\dot x\|
$$

If the monitored speed exceeds a safe threshold:

$$
\|\dot x\|>v_{\text{safe}}
$$

the safety system initiates a protective reaction.

This allows safer human access in restricted modes.

---

# 84–90 min — Safe Position and Workspace Monitoring

Similarly, safety may restrict the robot to a safe region.

For example:

$$
x_{\min}\le x\le x_{\max}
$$

or joint constraints:

$$
q_{\min}^{safe}
\le
q
\le
q_{\max}^{safe}
$$

If the robot approaches a forbidden region, the safety controller can stop or limit motion.

This can create virtual safety boundaries in addition to physical guarding.

---

# 90–96 min — Safe Direction Monitoring

In some tasks, motion may be allowed only in one direction.

For example, during a recovery operation, the robot may be permitted to move away from a hazard but not toward it.

This can be represented by checking:

$$
v^Tn
$$

where $n$ is a forbidden-direction vector.

If:

$$
v^Tn>0
$$

the motion may violate the allowed direction.

This illustrates how geometric information can support safety monitoring.

---

# 96–102 min — Redundancy

Safety systems often use redundancy.

Suppose a door has two independent switches.

Both should indicate closed before hazardous motion is permitted.

If one disagrees with the other, the system detects inconsistency.

Conceptually:

$$
s_1=s_2
$$

should normally hold.

If:

$$
s_1\neq s_2
$$

a fault is declared.

This reduces dependence on a single component.

---

# 102–108 min — Diversity

Redundancy means multiple channels.

Diversity means those channels are not identical.

For example, position may be monitored using:

- motor encoder;
- independent joint sensor.

If both are based on different technologies, they may be less likely to fail in exactly the same way.

So:

$$
\boxed{
\text{Redundancy}
+
\text{Diversity}
}
$$

can improve fault tolerance.

---

# 108–114 min — Fail-Safe Design

A fail-safe design tends toward a safe state when power or signal is lost.

A simple example is a normally engaged spring brake.

If electrical power disappears:

$$
\text{Brake}\rightarrow\text{Engaged}
$$

rather than released.

Another example is a safety input that requires active healthy signals to permit motion.

The general principle is:

$$
\boxed{
\text{Loss of Power or Signal Should Not Create a More Dangerous State}
}
$$

when practical.

---

# 114–120 min — Fault Detection

A robot should continuously monitor itself.

Possible faults include:

- encoder failure;
- motor overcurrent;
- overtemperature;
- communication loss;
- brake failure;
- excessive following error;
- unexpected torque.

Fault detection asks:

> Has something abnormal occurred?

Once detected, the next question is:

> What failed?

That is fault isolation.

---

# 120–126 min — Following Error Monitoring

Define:

$$
e_f=q_d-q
$$

During normal operation:

$$
|e_f|
$$

should remain small.

If:

$$
|e_f|>e_{\max}
$$

possible causes include:

- collision;
- drive saturation;
- mechanical blockage;
- motor failure;
- encoder error.

Following error is therefore a useful general diagnostic signal.

---

# 126–132 min — Torque Residual

Suppose our dynamic model predicts:

$$
\tau_{\text{model}}
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
$$

Measured or estimated actuator torque is:

$$
\tau_{\text{meas}}
$$

Define residual:

$$
\boxed{
r_\tau
=
\tau_{\text{meas}}
-
\tau_{\text{model}}
}
$$

A large residual may indicate:

- external contact;
- increased friction;
- payload change;
- mechanical fault.

This is a powerful diagnostic quantity.

---

# 132–138 min — Residual Thresholds

If:

$$
|r_\tau|>r_{\max}
$$

for a sufficient duration, the system may declare a fault.

But thresholds should not be too low.

Otherwise normal modeling error causes false alarms.

So fault detection involves balancing:

$$
\boxed{
\text{Sensitivity}
}
$$

against:

$$
\boxed{
\text{False Alarm Rate}
}
$$

This is a common diagnostics trade-off.

---

# 138–144 min — Sensor Plausibility

Suppose encoder position suddenly changes by:

$$
180^\circ
$$

within one millisecond.

That may be physically impossible.

So the controller can check:

$$
|q_k-q_{k-1}|
\le
\Delta q_{\max}
$$

Similarly:

$$
|\dot q_k-\dot q_{k-1}|
\le
\Delta\dot q_{\max}
$$

These plausibility checks can detect faulty data before it reaches the control algorithm.

---

# 144–150 min — Cross-Sensor Checking

If both motor and joint encoders exist, compare:

$$
q_{\text{joint}}
$$

with:

$$
\frac{\theta_m}{N}
$$

Define:

$$
\delta q
=
q_{\text{joint}}
-
\frac{\theta_m}{N}
$$

A slowly varying $\delta q$ may indicate compliance.

A sudden large change may indicate:

- encoder fault;
- gearbox damage;
- mechanical slip.

Redundant signals provide valuable diagnostic information.

---

# 150–156 min — Temperature Monitoring

Temperature is one of the most useful condition indicators.

Monitor:

- motor windings;
- servo drives;
- gearboxes;
- bearings;
- control cabinet.

If temperature rises gradually beyond historical values, possible causes include:

- increased friction;
- overload;
- cooling failure;
- bearing degradation.

Trend information is often more useful than a single absolute temperature.

---

# 156–162 min — Vibration Monitoring

Mechanical faults often appear as increased vibration.

A vibration sensor may measure acceleration:

$$
a(t)
$$

We can analyze both:

- time-domain RMS;
- frequency spectrum.

RMS vibration is:

$$
\boxed{
a_{\text{RMS}}
=
\sqrt{
\frac{1}{T}
\int_0^T a^2(t)dt
}
}
$$

An increasing RMS level may indicate degradation.

---

# 162–168 min — Frequency-Domain Diagnostics

Take the Fourier transform:

$$
A(f)=\mathcal{F}\{a(t)\}
$$

The spectrum can reveal:

- gear mesh frequency;
- bearing-related components;
- motor rotational frequency;
- structural resonances.

If a new spectral peak appears and grows over time, it may indicate developing damage.

This is the basis of vibration-based condition monitoring.

---

# 168–174 min — Gear Mesh Frequency

Suppose a gear has:

$$
z
$$

teeth and rotates at frequency:

$$
f_r
$$

Then the gear mesh frequency is approximately:

$$
\boxed{
f_g=z f_r
}
$$

Sidebands around gear mesh frequencies can indicate:

- wear;
- eccentricity;
- tooth damage.

This connects mechanical design directly to diagnostic signal analysis.

---

# 174–180 min — Bearing Condition Monitoring

Rolling bearings produce characteristic vibration frequencies when defects develop.

The exact frequencies depend on:

- number of rolling elements;
- geometry;
- shaft speed.

In practice, condition monitoring may use:

- envelope analysis;
- high-frequency vibration;
- temperature trends.

For this introductory course, the important idea is that bearing degradation often has measurable signatures before complete failure.

---

# 180–186 min — Motor Current Signature

Motor current can also provide diagnostic information.

If mechanical load changes, motor current changes.

Because:

$$
\tau_m=K_ti
$$

current is related to torque.

Therefore abnormal current patterns may indicate:

- increased friction;
- mechanical obstruction;
- load variation.

This is attractive because current measurement already exists in the servo drive.

---

# 186–192 min — Brake Diagnostics

A brake fault can be detected by comparing commanded and actual behavior.

For example:

1. command brake release;
2. verify feedback contact;
3. apply small test torque;
4. verify expected motion.

Or during shutdown:

1. command brake engage;
2. verify brake status;
3. reduce motor torque;
4. verify joint does not move.

Brake diagnostics are especially important on vertical axes.

---

# 192–198 min — Reliability Function

Reliability can be defined probabilistically.

Let:

$$
R(t)
$$

be the probability that the system performs its required function for time $t$ without failure.

For a simple constant failure-rate model:

$$
\boxed{
R(t)=e^{-\lambda t}
}
$$

where:

$$
\lambda
$$

is failure rate.

This model is simplified but useful for understanding basic reliability concepts.

---

# 198–204 min — Mean Time Between Failures

For a constant failure rate:

$$
\boxed{
\text{MTBF}
=
\frac{1}{\lambda}
}
$$

MTBF stands for mean time between failures.

A higher MTBF generally indicates greater reliability.

But MTBF alone does not tell us how quickly the robot can be repaired.

For that, we also need maintainability measures.

---

# 204–210 min — Mean Time to Repair

Let:

$$
\text{MTTR}
$$

be mean time to repair.

If a robot has high MTBF but takes several days to repair, production availability may still be poor.

A useful simplified availability expression is:

$$
\boxed{
A
=
\frac{\text{MTBF}}
{\text{MTBF}+\text{MTTR}}
}
$$

This shows that both reliability and maintainability matter.

---

# 210–216 min — Example of Availability

Suppose:

$$
\text{MTBF}=1000\text{ h}
$$

and:

$$
\text{MTTR}=10\text{ h}
$$

Then:

$$
A
=
\frac{1000}{1010}
$$

which is approximately:

$$
0.9901
$$

or about:

$$
99.0\%
$$

Now reduce MTTR to:

$$
2\text{ h}
$$

Then availability improves even though MTBF did not change.

This demonstrates the importance of maintainability.

---

# 216–222 min — Series Reliability

Suppose a robot system requires all major components to operate.

If subsystem reliabilities are:

$$
R_1,R_2,\ldots,R_n
$$

and failures are approximated as independent, system reliability is:

$$
\boxed{
R_{\text{series}}
=
\prod_{i=1}^nR_i
}
$$

Therefore adding more essential components can reduce overall reliability unless component quality is high.

This is why complex systems require careful reliability engineering.

---

# 222–228 min — Parallel Redundancy

Suppose either of two identical subsystems can perform the required function.

Then simplified parallel reliability is:

$$
\boxed{
R_{\text{parallel}}
=
1-(1-R_1)(1-R_2)
}
$$

Redundancy can improve reliability or safety.

But redundant systems also need fault detection and switching logic.

Redundancy is not automatically useful if the system cannot recognize which channel failed.

---

# 228–234 min — Common-Cause Failure

Two redundant channels may both fail from the same cause.

Examples:

- shared power supply failure;
- environmental overheating;
- software defect common to both channels.

This is called a common-cause failure.

Therefore real redundancy should consider:

$$
\boxed{
\text{Independence of Failure Modes}
}
$$

not simply duplication of hardware.

---

# 234–240 min — Failure Modes and Effects Analysis

A useful engineering method is to list possible failure modes.

For each component ask:

1. How can it fail?
2. What happens if it fails?
3. Can the failure be detected?
4. What is the severity?
5. What mitigation exists?

For example:

### Encoder failure

Effect:

$$
\text{Loss of position feedback}
$$

Detection:

- signal loss;
- plausibility check.

Mitigation:

- safe stop.

This systematic thinking is valuable during design.

---

# 240–246 min — Fault Tree Thinking

Another approach begins with a top hazardous event.

For example:

$$
\boxed{
\text{Uncontrolled Robot Motion}
}
$$

Then ask what combinations of failures could cause it.

Possible branches might include:

- controller failure;
- encoder failure;
- drive failure;
- brake failure.

Fault-tree reasoning helps identify weak points in safety architecture.

---

# 246–252 min — Corrective Maintenance

Now let us move to maintenance.

Corrective maintenance means:

> Repair after a failure occurs.

For example:

- replace a failed servo drive;
- repair a broken cable.

This is unavoidable for unexpected failures.

But relying only on corrective maintenance can produce excessive downtime.

---

# 252–258 min — Preventive Maintenance

Preventive maintenance is scheduled according to:

- time;
- cycles;
- operating hours.

Examples include:

- lubrication every $N$ hours;
- cable inspection every $N$ cycles;
- brake inspection every year.

The goal is to service components before failure probability becomes too high.

---

# 258–264 min — Predictive Maintenance

Predictive maintenance uses condition data to estimate when maintenance is needed.

Instead of saying:

"Replace gearbox every five years,"

we monitor indicators such as:

$$
T(t)
$$

temperature,

$$
a_{\text{RMS}}(t)
$$

vibration,

$$
i_{\text{RMS}}(t)
$$

motor current.

If trends deteriorate, maintenance is scheduled.

This can reduce unnecessary replacement while avoiding sudden failure.

---

# 264–270 min — Condition-Based Maintenance

Predictive maintenance is closely related to condition-based maintenance.

The maintenance decision is based on measured condition.

For example:

$$
a_{\text{RMS}}>a_{\text{warning}}
$$

may trigger inspection.

If:

$$
a_{\text{RMS}}>a_{\text{alarm}}
$$

operation may be stopped.

Using warning and alarm thresholds gives graduated responses.

---

# 270–276 min — Trend Analysis

A single measurement may be noisy.

Trend is often more meaningful.

Suppose gearbox temperature is:

$$
45^\circ C
$$

today.

That may be normal.

But if historical temperature was:

$$
35^\circ C
$$

under the same load, the increase may be significant.

So diagnostics should compare measurements against:

- absolute limits;
- historical baseline;
- operating condition.

---

# 276–282 min — Operating-Condition Normalization

Suppose motor current increases.

Is the motor failing?

Not necessarily.

Perhaps the payload is heavier.

Therefore condition data should be interpreted together with:

- payload;
- speed;
- acceleration;
- ambient temperature.

A better diagnostic metric may normalize measured torque against predicted torque:

$$
\boxed{
r_\tau
=
\tau_{\text{measured}}
-
\tau_{\text{expected}}
}
$$

This separates load effects from abnormal mechanical resistance.

---

# 282–288 min — Friction Trend Monitoring

Suppose a joint is commanded through the same low-speed motion periodically.

If required torque gradually increases:

$$
\tau_{\text{required}}(t)
\uparrow
$$

possible causes include:

- lubrication deterioration;
- bearing wear;
- seal friction.

This trend can be used as an early maintenance indicator.

---

# 288–294 min — Backlash Monitoring

Gearbox wear may increase backlash.

One possible diagnostic test is to reverse torque direction slowly and measure the difference between motor and joint motion.

If dead-zone angle increases:

$$
\Delta\theta_{\text{backlash}}
\uparrow
$$

then transmission wear may be developing.

This is another example of using robot sensors for self-diagnosis.

---

# 294–300 min — Brake Wear Monitoring

A holding brake may degrade over time.

Possible indicators include:

- increased holding slip;
- longer engagement time;
- abnormal current;
- failure to hold test load.

Periodic brake tests can detect degradation before complete failure.

This is particularly important for gravity-loaded joints.

---

# 300–306 min — Cable Life Monitoring

Repeated robot motion flexes cables.

Cable failure often depends on cycle count and bend radius.

A controller can track:

$$
N_{\text{cycles}}
$$

for high-motion axes.

Inspection may be scheduled after a defined number of cycles.

Cable carriers and dress packs should also be checked for:

- abrasion;
- twisting;
- broken strain relief.

---

# 306–312 min — Lubrication Management

Gear reducers and bearings require appropriate lubrication.

Problems include:

- insufficient lubrication;
- contamination;
- degraded grease;
- excessive lubricant.

Maintenance schedules may depend on:

- operating hours;
- temperature;
- duty cycle.

Poor lubrication can show up as rising friction torque and temperature.

---

# 312–318 min — Thermal Baseline

During commissioning, record normal temperatures at representative operating conditions.

For example:

$$
T_{\text{joint 2}}
=
55^\circ C
$$

after one hour at nominal payload.

This becomes a baseline.

Future operation can be compared against it.

Condition monitoring is much more powerful when baseline data exist.

---

# 318–324 min — Vibration Baseline

Similarly, record vibration spectra when the robot is healthy.

Later spectra can be compared.

If a new frequency component appears:

$$
A(f_k)
\uparrow
$$

this may indicate deterioration.

Baseline-based diagnostics are generally more reliable than generic thresholds alone.

---

# 324–330 min — Alarm Levels

A practical diagnostic system may use levels:

### Level 0 — Normal

No action.

### Level 1 — Advisory

Record deviation.

### Level 2 — Warning

Schedule inspection.

### Level 3 — Alarm

Reduce operation or stop.

This prevents every minor deviation from shutting down production while still providing early warning.

---

# 330–336 min — Fault Codes

Fault codes should be meaningful.

Bad message:

"Error 1234."

Better message:

"Joint 3 following error exceeded threshold during acceleration."

Useful diagnostic information may include:

- fault type;
- joint;
- timestamp;
- measured value;
- threshold;
- recent state history.

Good diagnostics reduce MTTR significantly.

---

# 336–342 min — Event Recorder

An event recorder can store several seconds of data before and after a fault.

For example:

$$
q_d,\ q,\ \dot q,\ \tau,\ i
$$

for:

$$
t\in[t_f-5\text{ s},t_f+2\text{ s}]
$$

where $t_f$ is fault time.

This is extremely valuable for diagnosing rare intermittent faults.

---

# 342–348 min — Health Index

Multiple measurements can be combined into a health indicator.

For example:

$$
\boxed{
H
=
w_1h_T
+
w_2h_V
+
w_3h_I
+
w_4h_E
}
$$

where terms represent normalized indicators for:

- temperature;
- vibration;
- current;
- tracking error.

A falling health index can trigger maintenance planning.

The exact formulation depends on the robot and available data.

---

# 348–354 min — Remaining Useful Life Concept

A more advanced predictive-maintenance system may estimate remaining useful life:

$$
\boxed{
RUL(t)
}
$$

That means predicted time until a component reaches an unacceptable condition.

RUL estimates can be based on:

- degradation trends;
- statistical models;
- machine learning.

For introductory robotics, the important point is that maintenance can move from fixed schedules toward condition-informed decisions.

---

# 354–360 min — Maintenance Data Quality

Predictive maintenance is only as good as its data.

Poor data can come from:

- inconsistent sampling;
- sensor drift;
- changed operating conditions;
- missing timestamps.

Therefore condition-monitoring systems require the same careful engineering as control systems.

A poor diagnostic algorithm cannot compensate for poor measurements.

---

# 360–366 min — Lifecycle Configuration Management

Throughout robot life, parameters change.

Examples:

- replaced motor;
- new gearbox;
- updated firmware;
- new tool;
- recalibrated TCP.

These changes should be recorded.

Otherwise future diagnostic data become difficult to interpret.

Configuration history is part of lifecycle management.

---

# 366–372 min — Spare Parts Strategy

Maintainability also depends on spare parts.

Critical components may include:

- servo drive;
- encoder;
- brake;
- communication module;
- cable harness.

If a rare proprietary part requires months to replace, availability suffers.

So maintenance planning includes logistics, not only engineering.

---

# 372–378 min — Modular Design

A modular robot is easier to repair.

For example, suppose a complete joint module can be replaced without disassembling the whole arm.

This reduces:

$$
\text{MTTR}
$$

and increases availability.

Modularity may slightly increase initial design complexity, but it can greatly improve lifecycle performance.

---

# 378–384 min — Calibration After Component Replacement

Suppose a gearbox or motor is replaced.

Do we simply restart the robot?

Usually not.

Possible requirements include:

- joint-zero recalibration;
- encoder offset update;
- backlash check;
- servo retuning.

Similarly, replacing a tool requires TCP verification.

Maintenance must therefore be connected with calibration procedures.

---

# 384–390 min — Post-Maintenance Validation

After maintenance:

1. inspect work;
2. verify wiring;
3. verify encoder direction;
4. test at low speed;
5. verify brakes;
6. verify limits;
7. run calibration check;
8. return to normal operation gradually.

This is essentially a mini-commissioning process.

---

# 390–396 min — Safety During Maintenance

Maintenance introduces special hazards.

The robot may need to be:

- powered;
- partially energized;
- manually moved.

Procedures should ensure unexpected motion cannot occur.

Energy sources may include:

- electrical power;
- stored hydraulic pressure;
- compressed air;
- gravitational potential energy.

All must be considered.

---

# 396–402 min — Stored Mechanical Energy

Even when electrical power is disconnected, energy may remain.

Examples:

- compressed springs;
- counterweights;
- elevated robot links;
- pneumatic pressure.

Potential energy is:

$$
\boxed{
E_p=mgh
}
$$

A raised robot arm can therefore still present a hazard after electrical shutdown.

This is a good example of why safety analysis must include all energy forms.

---

# 402–408 min — Reliability Growth During Development

Early prototypes often fail frequently.

As failures are discovered and corrected, reliability improves.

This process is sometimes called reliability growth.

The key is to treat every failure as data.

For each failure:

1. identify root cause;
2. correct design;
3. verify correction;
4. update documentation.

Repeatedly resetting a fault without finding the cause does not improve reliability.

---

# 408–414 min — Root Cause Analysis

Suppose joint 4 repeatedly faults on overcurrent.

Do not immediately conclude:

"The servo drive is bad."

Possible causes include:

- excessive friction;
- bad bearing;
- too aggressive acceleration;
- brake not releasing fully;
- incorrect gain.

Root cause analysis asks:

> What physical mechanism created the observed symptom?

This is essential for effective maintenance.

---

# 414–420 min — Five-Why Thinking

A simple root-cause method is repeatedly asking "Why?"

Example:

Why did the robot stop?

Because joint 2 exceeded following error.

Why?

Because motor torque saturated.

Why?

Because friction increased.

Why?

Because gearbox lubrication degraded.

Why?

Because maintenance interval was exceeded.

The final action should address the root cause, not just clear the fault.

---

# 420–426 min — Design for Diagnostics

Diagnostics should be considered during design.

For example, adding a temperature sensor may cost little but greatly improve maintenance information.

Similarly, dual encoders can provide both control and diagnostic benefits.

A good robot is designed not only to operate, but also to explain when it is unhealthy.

That is an important engineering principle.

---

# 426–432 min — Design for Maintainability

Examples of maintainability features include:

- accessible lubrication ports;
- removable covers;
- modular cable harnesses;
- quick-change drives;
- stored calibration parameters.

A component that takes 10 minutes to replace is very different operationally from one that takes 10 hours.

This affects MTTR and availability.

---

# 432–438 min — Safety Diagnostics

Safety systems should also diagnose themselves where possible.

Examples include:

- cross-monitoring redundant channels;
- detecting welded relay contacts;
- monitoring brake feedback;
- verifying sensor plausibility.

A safety function that fails silently can be worse than one that causes an immediate fault.

Therefore diagnostic coverage is important.

---

# 438–444 min — Latent Fault

A latent fault is one that exists but is not immediately visible.

For example, one channel of a redundant emergency-stop circuit may fail.

The robot continues operating because the second channel still works.

If that failure is not detected, the system has lost redundancy.

So periodic testing and self-diagnostics are used to reveal latent faults.

---

# 444–450 min — Proof Testing

Some safety functions are periodically tested.

For example:

- emergency stop;
- door interlock;
- brake holding;
- protective scanner.

The goal is to verify the safety function actually works, not merely that software thinks it works.

Testing intervals depend on the system and safety design.

---

# 450–456 min — Human Factors

Safety also depends on operator behavior.

Controls should be:

- clearly labeled;
- logically arranged;
- difficult to misuse.

Fault messages should be understandable.

Maintenance procedures should be unambiguous.

A technically correct system can still be unsafe if human interaction is confusing.

---

# 456–462 min — Safe Teaching Mode

During manual teaching, an operator may be close to the robot.

Therefore the system may use:

- reduced speed;
- hold-to-run device;
- enabling switch;
- restricted motion.

The goal is to reduce hazard while still allowing necessary programming and setup work.

---

# 462–468 min — Collaborative Robot Considerations

For robots designed to operate near people, control may additionally monitor:

- speed;
- force;
- power;
- separation distance.

The mechanical design may also include:

- rounded surfaces;
- lower moving mass;
- torque sensing.

Collaborative operation is therefore a combination of:

$$
\boxed{
\text{Mechanical Design}
+
\text{Sensing}
+
\text{Control}
+
\text{Risk Assessment}
}
$$

not merely a software mode.

---

# 468–474 min — Reliability and Safety Interaction

A failed encoder can be both:

- a reliability issue;
- a safety issue.

A failed cooling fan may first reduce reliability, then later cause drive shutdown.

Therefore safety and reliability engineering should exchange information.

The same diagnostic data can often serve both purposes.

---

# 474–480 min — Overall Maintenance Strategy

A balanced maintenance strategy may include:

### Corrective

Repair unpredictable failures.

### Preventive

Service based on time or cycles.

### Predictive

Service based on condition trends.

A mature robot system uses all three.

The balance depends on:

- component criticality;
- failure consequences;
- replacement cost;
- available diagnostics.

---

# 480–486 min — Example: Joint Gearbox Health Monitoring

Suppose joint 2 gearbox is critical.

We monitor:

$$
T_g
$$

gearbox temperature,

$$
a_{\text{RMS}}
$$

vibration,

$$
r_\tau
$$

torque residual,

and:

$$
\Delta\theta_{\text{backlash}}
$$

backlash estimate.

If all four gradually increase, there is strong evidence of gearbox deterioration.

This is more reliable than relying on only one sensor.

---

# 486–492 min — Example: Cable Degradation

Suppose encoder communication faults occur only when joint 5 reaches certain angles.

This suggests a motion-dependent wiring problem.

Possible cause:

- cable conductor partially broken;
- connector strain;
- cable bend fatigue.

A diagnostic system can correlate fault occurrence with:

$$
q_5
$$

and reveal the pattern.

This shows the value of logging contextual data.

---

# 492–498 min — Example: Brake Fault

Suppose after power-down, a vertical axis slowly moves.

Possible causes:

- brake wear;
- contamination;
- wrong brake timing.

A periodic holding test can detect this before catastrophic failure.

For example:

1. hold load with servo;
2. engage brake;
3. reduce motor torque;
4. monitor:

$$
|\Delta q|
$$

If displacement exceeds threshold, maintenance is required.

---

# 498–504 min — Example: Encoder Drift or Slip

Suppose an absolute encoder coupling slips mechanically.

Motor position may remain internally consistent but no longer correspond to true joint angle.

If a joint-side reference sensor or calibration fixture exists, periodic comparison can detect this.

This is another reason independent reference checks are valuable.

---

# 504–510 min — Common Student Mistakes

Let us review common mistakes.

### Mistake 1

Thinking emergency stop and normal stop are the same.

### Mistake 2

Assuming torque-off is always the safest response.

Gravity-loaded axes complicate this.

### Mistake 3

Using only software limits for safety.

### Mistake 4

Assuming redundancy automatically guarantees safety.

Common-cause failure must be considered.

### Mistake 5

Ignoring latent faults.

A redundant channel may already be lost without obvious symptoms.

---

# 510–516 min — More Common Mistakes

### Mistake 6

Replacing components without recalibration.

### Mistake 7

Using only fixed maintenance schedules when useful condition data are available.

### Mistake 8

Diagnosing from one signal without considering operating condition.

### Mistake 9

Clearing repeated faults without root-cause analysis.

### Mistake 10

Treating maintenance documentation as unimportant.

Maintenance history is critical diagnostic data.

---

# 516–522 min — Complete Safety and Reliability Architecture

We can summarize the architecture as four layers.

### Layer 1 — Prevention

Safe mechanical design.

### Layer 2 — Monitoring

Sensors and safety logic.

### Layer 3 — Protective Reaction

Stop, limit, or brake.

### Layer 4 — Diagnostics and Maintenance

Find degradation before recurrence.

So:

$$
\boxed{
\text{Prevent}
\rightarrow
\text{Detect}
\rightarrow
\text{Protect}
\rightarrow
\text{Maintain}
}
$$

This is a useful lifecycle view.

---

# 522–528 min — Reliability Metrics Summary

Remember:

$$
\boxed{
R(t)=e^{-\lambda t}
}
$$

for the simple constant-rate model.

$$
\boxed{
\text{MTBF}=\frac{1}{\lambda}
}
$$

And availability:

$$
\boxed{
A=
\frac{\text{MTBF}}
{\text{MTBF}+\text{MTTR}}
}
$$

These equations are simple, but they give valuable system-level insight.

---

# 528–534 min — Diagnostic Metrics Summary

Useful diagnostic quantities include:

Following error:

$$
\boxed{
e_f=q_d-q
}
$$

Torque residual:

$$
\boxed{
r_\tau
=
\tau_{\text{meas}}
-
\tau_{\text{model}}
}
$$

Vibration RMS:

$$
\boxed{
a_{\text{RMS}}
=
\sqrt{\frac{1}{T}\int_0^Ta^2dt}
}
$$

Backlash estimate:

$$
\boxed{
\Delta\theta_{\text{backlash}}
}
$$

Temperature trend:

$$
\boxed{
\frac{dT}{dt}
}
$$

These measurements together can reveal system health.

---

# 534–540 min — Maintenance Decision Matrix

A practical maintenance decision may consider:

$$
\boxed{
\text{Severity}
\times
\text{Probability}
\times
\text{Detectability}
}
$$

conceptually.

A component with:

- severe failure consequence;
- increasing failure probability;
- poor detectability

deserves more preventive attention.

A noncritical component with easy detection may be suitable for corrective maintenance.

Maintenance policy should depend on risk and economics.

---

# 540–546 min — Lifecycle Perspective

Robot engineering does not end at commissioning.

The lifecycle is:

$$
\boxed{
\text{Design}
\rightarrow
\text{Build}
\rightarrow
\text{Commission}
\rightarrow
\text{Operate}
\rightarrow
\text{Maintain}
\rightarrow
\text{Upgrade}
\rightarrow
\text{Retire}
}
$$

Safety, calibration, software, and documentation must be maintained through this entire lifecycle.

---

# 546–552 min — Final Engineering Perspective

A robot that works perfectly for ten minutes in a laboratory is not automatically a good industrial robot.

A good industrial robot should:

- work accurately;
- detect degradation;
- fail predictably;
- protect users;
- be repairable;
- recover quickly.

Therefore:

$$
\boxed{
\text{Industrial Robotics}
=
\text{Performance Engineering}
+
\text{Lifecycle Engineering}
}
$$

---

# 552–558 min — Final Summary

Let us summarize today's most important ideas.

Safety asks:

$$
\boxed{
\text{Can the system prevent unacceptable harm?}
}
$$

Reliability asks:

$$
\boxed{
\text{Can the system continue performing its function?}
}
$$

Diagnostics ask:

$$
\boxed{
\text{Can we detect and identify abnormal behavior?}
}
$$

Maintenance asks:

$$
\boxed{
\text{Can we restore and preserve performance efficiently?}
}
$$

A safe robotic system uses layered protection:

$$
\boxed{
\text{Mechanical Design}
+
\text{Safety Monitoring}
+
\text{Protective Stops}
+
\text{Braking}
}
$$

A reliable robotic system monitors:

$$
q,\ \dot q,\ \tau,\ i,\ T,\ a
$$

and derives useful indicators such as:

$$
e_f=q_d-q
$$

$$
r_\tau=\tau_{\text{meas}}-\tau_{\text{model}}
$$

Reliability can be described by:

$$
R(t)
$$

MTBF and availability.

Maintenance can be:

- corrective;
- preventive;
- predictive.

The most important practical idea is:

$$
\boxed{
\text{The best robot is not merely one that performs well when healthy, but one that remains understandable and controllable as it ages and fails.}
}
$$

---

# 558–565 min — Review Questions

Please review these questions:

1. What is the difference between safety and reliability?
2. What is a hazard?
3. How is risk related conceptually to probability and severity?
4. What are the major mechanical hazards of an industrial robot?
5. What is layered risk reduction?
6. What is the difference between normal stop, protective stop, and emergency stop?
7. Why can immediate torque removal be unsafe on a vertical axis?
8. What is the concept of safe torque disable?
9. Why does brake control matter for safety?
10. What is safe-speed monitoring?
11. What is safe-position monitoring?
12. What is redundancy?
13. What is diversity?
14. What is fail-safe design?
15. What is following-error monitoring?
16. What is a torque residual?
17. Why are residual thresholds necessary?
18. What is sensor plausibility checking?
19. How can dual encoders support diagnostics?
20. Why is temperature trend useful?
21. What can vibration spectra reveal?
22. What is gear mesh frequency?
23. How can motor current be used diagnostically?
24. What is MTBF?
25. What is MTTR?
26. How is availability calculated?
27. How does series-system reliability differ from parallel redundancy?
28. What is common-cause failure?
29. What is failure modes and effects analysis?
30. What is corrective maintenance?
31. What is preventive maintenance?
32. What is predictive maintenance?
33. Why are baselines important in condition monitoring?
34. What is torque-residual trend monitoring?
35. How can backlash growth indicate gearbox wear?
36. Why should brake holding ability be tested periodically?
37. Why is root-cause analysis better than repeatedly clearing faults?
38. What is a latent fault?
39. Why should safety systems perform self-diagnostics?
40. Why should post-maintenance validation resemble a mini-commissioning process?

The next section is **6-5. Complete Robot Design Case Study and System Integration**, where we can combine all six chapters into one complete example: define a robot task, select the mechanism, calculate kinematics, size actuators, design sensors and servo architecture, plan trajectories, choose control methods, implement safety, calibrate the system, and validate the final robot step by step.

## Prompt:
9/26/2026, 3:58:28 AM

next question, in more detail.

## Response:
9/26/2026, 3:58:31 AM

# Section 6-5. Complete Robot Design Case Study and System Integration

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous sections of Chapter 6, we studied robot implementation from several viewpoints:

- hardware integration;
- real-time software;
- calibration and commissioning;
- safety;
- reliability;
- diagnostics;
- maintenance.

Today, we will bring the entire course together in one complete engineering case study.

The purpose of today's lecture is not to introduce one isolated theory.

Instead, we will answer the question:

> How do we go from an application requirement to a complete working robot system?

We will move through the entire chain:

$$
\boxed{
\text{Task Requirement}
\rightarrow
\text{Mechanism}
\rightarrow
\text{Kinematics}
\rightarrow
\text{Dynamics}
\rightarrow
\text{Actuator Sizing}
\rightarrow
\text{Planning}
\rightarrow
\text{Control}
\rightarrow
\text{Implementation}
\rightarrow
\text{Calibration}
\rightarrow
\text{Validation}
}
$$

This section is especially important because this is how real robot engineering is done.

---

# 0–6 min — Case Study Definition

Let us define the example.

We want to design a six-axis industrial robot for machine loading.

The robot must pick up a metal component from a conveyor and place it inside a CNC machine.

Assume the following preliminary requirements:

- maximum payload: $20\text{ kg}$;
- maximum horizontal reach: approximately $1.5\text{ m}$;
- six controlled revolute joints;
- required repeated positioning accuracy: high enough for automatic loading;
- moderate-to-high cycle speed;
- gripper mass: $5\text{ kg}$;
- workpiece mass: up to $20\text{ kg}$.

Therefore total tool-side moving payload may be:

$$
\boxed{
m_p=25\text{ kg}
}
$$

including the gripper.

We also want:

- automatic collision-free motion;
- encoder-based servo control;
- safety guarding;
- force or torque monitoring;
- automatic fault diagnostics.

---

# 6–12 min — Step 1: Functional Decomposition

Before selecting motors or writing software, break the task into functions.

The robot must:

1. detect that a workpiece is available;
2. move to the pickup pose;
3. open the gripper;
4. approach the part;
5. grip the part;
6. verify successful gripping;
7. lift the part;
8. move toward the CNC machine;
9. avoid fixtures and machine structure;
10. insert the part;
11. release the part;
12. retract safely;
13. return for the next workpiece.

So the robot needs more than just joint motion.

It also needs:

- sensing;
- gripper control;
- machine communication;
- task logic;
- safety logic.

This is why robot-system design begins from the task, not from the motor catalog.

---

# 12–18 min — Step 2: Selecting the Robot Mechanism

For this application, a six-axis articulated serial manipulator is appropriate.

Why?

Because it provides:

- large workspace;
- flexible orientation;
- access around machine structures;
- compact base footprint.

We choose six revolute joints:

$$
\boxed{
R-R-R-R-R-R
}
$$

The first three joints mainly determine wrist position.

The last three mainly determine tool orientation.

This gives the classical industrial-arm architecture.

---

# 18–24 min — Degrees of Freedom

Why six joints?

A rigid body in three-dimensional space requires:

- three coordinates for position;
- three coordinates for orientation.

So the end-effector pose has six degrees of freedom.

We write:

$$
x=
\begin{bmatrix}
p\\
\phi
\end{bmatrix}
$$

with:

$$
p=
\begin{bmatrix}
x\\y\\z
\end{bmatrix}
$$

and some orientation representation.

Therefore:

$$
\boxed{
n=6
}
$$

joints give the minimum general mobility for arbitrary rigid-body pose control.

---

# 24–30 min — Step 3: Preliminary Link Dimensions

Suppose we choose approximate dimensions:

$$
L_1=0.50\text{ m}
$$

for the upper arm,

$$
L_2=0.60\text{ m}
$$

for the forearm,

and approximately:

$$
L_3=0.35\text{ m}
$$

from wrist center to tool center.

Then approximate maximum reach is:

$$
L_{\text{reach}}
\approx
L_1+L_2+L_3
$$

so:

$$
L_{\text{reach}}
\approx
0.50+0.60+0.35
$$

$$
\boxed{
L_{\text{reach}}\approx1.45\text{ m}
}
$$

This is close to our 1.5 m requirement.

Detailed design would later include offsets and joint-body geometry.

---

# 30–36 min — Workspace Verification

A robot should not merely have enough maximum reach.

The entire required workspace must be reachable.

We therefore identify important task poses:

$$
P_1=\text{pickup pose}
$$

$$
P_2=\text{lift pose}
$$

$$
P_3=\text{machine approach pose}
$$

$$
P_4=\text{insertion pose}
$$

For each pose, solve inverse kinematics:

$$
\boxed{
q=f^{-1}(x_d)
}
$$

Then verify:

$$
q_{i,\min}
\le
q_i
\le
q_{i,\max}
$$

for every joint.

This is a much better method than checking maximum reach alone.

---

# 36–42 min — Orientation Requirement

The workpiece must be oriented correctly when inserted into the machine.

Therefore the target is not only:

$$
p_d
$$

but the full pose:

$$
\boxed{
T_d=
\begin{bmatrix}
R_d&p_d\\
0&1
\end{bmatrix}
}
$$

This is important.

Many robot-design mistakes occur because people initially consider only position.

But a robot may reach the correct point while having the wrong wrist orientation.

---

# 42–48 min — Step 4: Coordinate Frames

Let us define the main coordinate frames.

$$
\{W\}
$$

world or cell frame.

$$
\{B\}
$$

robot base frame.

$$
\{F\}
$$

robot flange frame.

$$
\{T\}
$$

tool-center-point frame.

$$
\{M\}
$$

machine fixture frame.

$$
\{C\}
$$

conveyor frame.

Then, for example:

$$
{}^WT_B
$$

locates the robot base in the workcell.

The pickup pose may be defined as:

$$
{}^CT_T
$$

and converted into the robot base frame through:

$$
\boxed{
{}^BT_T
=
({}^WT_B)^{-1}
{}^WT_C
{}^CT_T
}
$$

Coordinate management is fundamental to implementation.

---

# 48–54 min — Step 5: Forward Kinematics

For the six-axis robot:

$$
{}^0T_6
=
{}^0T_1
{}^1T_2
{}^2T_3
{}^3T_4
{}^4T_5
{}^5T_6
$$

Using standard DH representation:

$$
{}^{i-1}T_i
=
R_z(\theta_i)
T_z(d_i)
T_x(a_i)
R_x(\alpha_i)
$$

The software implementation must compute:

$$
\boxed{
T_0^6=f(q)
}
$$

at every required configuration.

The tool transform then gives:

$$
\boxed{
T_0^T
=
T_0^6T_6^T
}
$$

This allows us to predict the actual TCP pose from encoder positions.

---

# 54–60 min — Step 6: Inverse Kinematics

The machine-loading task specifies desired tool poses.

Therefore the controller needs:

$$
\boxed{
q=f^{-1}(T_d)
}
$$

For a typical six-axis industrial arm with a spherical wrist, inverse kinematics can often be divided into:

1. wrist-center position problem;
2. wrist-orientation problem.

If the tool offset is $d_6$ along the tool axis:

$$
\boxed{
p_W
=
p_6-d_6a
}
$$

Then the first three joints position the wrist center.

The last three determine orientation.

---

# 60–66 min — Multiple IK Solutions

A six-axis industrial robot may have several inverse-kinematic solutions.

Possible branches include:

- shoulder left/right;
- elbow up/down;
- wrist flip/non-flip.

So the goal pose may correspond to:

$$
q_g^{(1)},q_g^{(2)},\ldots,q_g^{(N)}
$$

We should not simply select the first solution returned.

Instead, evaluate each one using criteria such as:

$$
J
=
w_1J_{\text{distance}}
+
w_2J_{\text{collision}}
+
w_3J_{\text{singularity}}
+
w_4J_{\text{joint margin}}
$$

This integrates inverse kinematics with path planning.

---

# 66–72 min — Step 7: Singularity Check

We need the Jacobian:

$$
\boxed{
\dot x=J(q)\dot q
}
$$

A singularity occurs when:

$$
\operatorname{rank}(J)
$$

drops.

For a six-axis robot, we should monitor quantities such as:

$$
\sigma_{\min}(J)
$$

or condition number:

$$
\boxed{
\kappa(J)
=
\frac{\sigma_{\max}}
{\sigma_{\min}}
}
$$

If $\sigma_{\min}$ becomes very small, joint speeds may become excessively large for modest Cartesian motion.

Therefore the chosen task poses and paths should avoid poor singularity regions where possible.

---

# 72–78 min — Manipulability Criterion

Another useful measure is:

$$
\boxed{
w(q)
=
\sqrt{\det(JJ^T)}
}
$$

A low value indicates reduced manipulability.

When selecting among several IK solutions, we may prefer one with higher manipulability.

For example:

$$
J_{\text{sing}}
=
\frac{1}{w(q)+\varepsilon}
$$

can be added to the planning cost.

This helps avoid configurations that are technically reachable but kinematically undesirable.

---

# 78–84 min — Step 8: Preliminary Mass Model

Now we move from kinematics to dynamics.

Suppose approximate masses are:

- upper arm: $m_2=40\text{ kg}$;
- forearm: $m_3=30\text{ kg}$;
- wrist assembly: $m_w=15\text{ kg}$;
- gripper + maximum workpiece: $m_p=25\text{ kg}$.

Joint 2 may need to support much of this mass against gravity.

So joint 2 is likely one of the most demanding joints.

This is typical in articulated robots.

---

# 84–90 min — Static Shoulder Torque Estimate

Let us make a conservative static estimate.

Assume the arm is approximately horizontal.

Suppose:

- upper-arm center of mass at $0.25\text{ m}$;
- forearm center of mass located $0.50+0.30=0.80\text{ m}$ from joint 2;
- wrist center around $1.10\text{ m}$;
- payload center around $1.35\text{ m}$.

Then gravity torque around joint 2 is approximately:

$$
\tau_{g2}
=
m_2g(0.25)
+
m_3g(0.80)
+
m_wg(1.10)
+
m_pg(1.35)
$$

Substitute:

$$
\tau_{g2}
=
40(9.81)(0.25)
+
30(9.81)(0.80)
+
15(9.81)(1.10)
+
25(9.81)(1.35)
$$

---

# 90–96 min — Static Torque Numerical Calculation

Calculate each contribution.

Upper arm:

$$
40(9.81)(0.25)
=
98.1\text{ N m}
$$

Forearm:

$$
30(9.81)(0.80)
\approx235.4\text{ N m}
$$

Wrist:

$$
15(9.81)(1.10)
\approx161.9\text{ N m}
$$

Payload:

$$
25(9.81)(1.35)
\approx331.1\text{ N m}
$$

Total:

$$
\tau_{g2}
\approx
98.1+235.4+161.9+331.1
$$

$$
\boxed{
\tau_{g2}\approx826.5\text{ N m}
}
$$

This is only the static gravitational component.

---

# 96–102 min — Dynamic Torque Requirement

During acceleration, additional torque is required.

The full joint dynamics are:

$$
\boxed{
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
}
$$

Suppose dynamic acceleration adds another:

$$
400\text{ N m}
$$

at the shoulder during a demanding motion.

Then required torque may approach:

$$
826+400
\approx
1226\text{ N m}
$$

Before adding design margin.

This shows why industrial shoulder joints need substantial torque capability.

---

# 102–108 min — Step 9: Reducer Selection

Suppose joint 2 uses a reducer with:

$$
N=120
$$

and efficiency:

$$
\eta=0.85
$$

Then motor torque required for:

$$
\tau_j=1226\text{ N m}
$$

is approximately:

$$
\tau_m
=
\frac{\tau_j}
{\eta N}
$$

so:

$$
\tau_m
=
\frac{1226}
{0.85(120)}
$$

$$
\boxed{
\tau_m\approx12.0\text{ N m}
}
$$

This shows how a high-ratio reducer makes the motor torque manageable.

---

# 108–114 min — Peak and Continuous Torque

But should we select a motor with exactly 12 N·m torque?

No.

We must distinguish:

- continuous torque;
- peak torque.

Suppose 12 N·m occurs only briefly.

The continuous RMS torque may be:

$$
\tau_{\text{RMS}}=6\text{ N m}
$$

Then we need a motor satisfying something like:

$$
\tau_{\text{continuous,rated}}
>
6\text{ N m}
$$

and:

$$
\tau_{\text{peak,rated}}
>
12\text{ N m}
$$

with appropriate engineering margin.

---

# 114–120 min — Speed Requirement

Suppose maximum joint speed is:

$$
\dot q_{2,\max}
=
120^\circ/\text{s}
$$

Convert to radians per second:

$$
120^\circ/\text{s}
=
\frac{2\pi}{3}\text{ rad/s}
$$

approximately:

$$
2.094\text{ rad/s}
$$

Motor speed is:

$$
\omega_m
=
N\omega_j
$$

so:

$$
\omega_m
=
120(2.094)
$$

$$
\boxed{
\omega_m\approx251\text{ rad/s}
}
$$

Convert to rpm:

$$
n
=
\omega
\frac{60}{2\pi}
$$

giving about:

$$
\boxed{
2400\text{ rpm}
}
$$

So our motor must provide required torque around this speed range.

---

# 120–126 min — Reflected Inertia

Suppose joint-side load inertia is approximately:

$$
J_L=30\text{ kg m}^2
$$

With:

$$
N=120
$$

reflected to the motor:

$$
J_{L,m}
=
\frac{30}{120^2}
$$

$$
=
\frac{30}{14400}
$$

$$
\boxed{
J_{L,m}\approx0.00208\text{ kg m}^2
}
$$

If motor rotor inertia is:

$$
J_m=0.0015\text{ kg m}^2
$$

the inertia ratio is:

$$
R_J
=
\frac{0.00208}{0.0015}
$$

$$
\boxed{
R_J\approx1.39
}
$$

This is a favorable preliminary value.

---

# 126–132 min — Step 10: Brake Selection

Joint 2 is gravity-loaded.

Therefore, if power fails, the arm must not fall.

The brake must be able to hold the gravitational load with suitable margin.

If motor-side holding torque corresponding to the maximum joint gravitational torque is:

$$
\tau_{m,g}
=
\frac{826.5}
{0.85(120)}
$$

$$
\approx8.1\text{ N m}
$$

the brake must safely exceed the required holding torque at its installation point, considering safety factors and actual drive architecture.

The brake should not be sized merely for normal operating torque.

---

# 132–138 min — Step 11: Encoder Selection

Suppose motor encoder resolution is:

$$
2^{20}
=
1{,}048{,}576
$$

counts per motor revolution.

Motor angular resolution is:

$$
\Delta\theta_m
=
\frac{2\pi}
{1{,}048{,}576}
$$

At a reduction ratio of 120, ideal joint resolution is:

$$
\Delta q
=
\frac{2\pi}
{120\times1{,}048{,}576}
$$

approximately:

$$
\boxed{
5.0\times10^{-8}\text{ rad}
}
$$

This is extremely fine.

But again, output accuracy will be limited much more by:

- gearbox transmission error;
- elasticity;
- structural deformation;
- calibration.

---

# 138–144 min — Joint-Side Encoder Decision

For a high-accuracy machine-loading robot, should we add joint-side encoders?

Possibly.

Motor encoder only measures motor position.

If the gearbox has deformation:

$$
\theta_s
$$

then:

$$
q
\neq
\frac{\theta_m}{N}
$$

A joint-side encoder can measure actual output position.

This can improve:

- accuracy;
- calibration;
- diagnostics.

The trade-off is:

- cost;
- wiring;
- controller complexity.

This is an example of a system-level engineering decision.

---

# 144–150 min — Step 12: Mechanical Stiffness Check

Suppose the tool experiences a horizontal force:

$$
F=200\text{ N}
$$

If Cartesian stiffness in that direction is:

$$
K_x=100{,}000\text{ N/m}
$$

then deflection is:

$$
\delta x
=
\frac{F}{K_x}
$$

$$
=
\frac{200}{100000}
$$

$$
\boxed{
\delta x=0.002\text{ m}=2\text{ mm}
}
$$

For machine loading, 2 mm may be excessive near insertion.

Therefore we may need:

- higher stiffness;
- lower external force;
- slower insertion;
- compliance control;
- better fixture alignment.

---

# 150–156 min — Step 13: Structural Natural Frequency

Suppose equivalent stiffness is:

$$
k=2\times10^6\text{ N/m}
$$

and equivalent moving mass is:

$$
m=100\text{ kg}
$$

Then:

$$
\omega_n
=
\sqrt{\frac{k}{m}}
$$

$$
=
\sqrt{\frac{2\times10^6}{100}}
$$

$$
=
\sqrt{20000}
$$

$$
\boxed{
\omega_n\approx141.4\text{ rad/s}
}
$$

Frequency is:

$$
f_n
=
\frac{\omega_n}{2\pi}
$$

$$
\boxed{
f_n\approx22.5\text{ Hz}
}
$$

Servo tuning must consider this flexible mode.

---

# 156–162 min — Step 14: Sensor Architecture

For our case-study robot, we choose:

- absolute motor encoders;
- optional joint-side encoders on major axes;
- motor-current sensing;
- brake status sensors;
- gripper open/closed sensors;
- part-present sensor;
- optional wrist force/torque sensor.

The robot therefore has both:

$$
\boxed{
\text{Proprioceptive Sensors}
}
$$

measuring internal state,

and:

$$
\boxed{
\text{Exteroceptive Sensors}
}
$$

measuring the environment.

---

# 162–168 min — Part Detection

At the conveyor, the system may use:

- photoelectric sensor;
- proximity sensor;
- vision.

Suppose vision gives workpiece pose:

$$
{}^CT_P
$$

The robot converts this to base coordinates:

$$
{}^BT_P
=
{}^BT_C
{}^CT_P
$$

The pickup pose is then derived from the workpiece pose plus a gripper offset.

This is a practical use of homogeneous transformations.

---

# 168–174 min — Step 15: Gripper Design

The end-effector must safely hold the 20 kg part.

Suppose a friction gripper uses two opposing fingers.

If coefficient of friction is:

$$
\mu=0.3
$$

and total normal clamping force is:

$$
N_c
$$

then approximate friction capacity is:

$$
F_f=\mu N_c
$$

To support:

$$
mg=20(9.81)=196.2\text{ N}
$$

with safety factor $S=2.5$:

$$
F_{f,\text{req}}
=
2.5(196.2)
$$

$$
\boxed{
F_{f,\text{req}}\approx490.5\text{ N}
}
$$

Therefore:

$$
N_c
\ge
\frac{490.5}{0.3}
$$

$$
\boxed{
N_c\ge1635\text{ N}
}
$$

This is only a simplified first estimate.

---

# 174–180 min — Gripper Verification

The real gripper design must also consider:

- acceleration;
- part geometry;
- contamination;
- friction variability.

If robot acceleration is:

$$
a=5\text{ m/s}^2
$$

the effective tangential force increases.

A rough combined requirement may consider:

$$
F_{\text{load}}
=
m\sqrt{g^2+a^2}
$$

before applying a safety factor.

So gripper design and robot trajectory design are coupled.

Higher acceleration demands stronger gripping.

---

# 180–186 min — Step 16: Path Planning

Now we have the mechanical system.

We need collision-free motion.

Define:

$$
q_s
$$

pickup configuration,

and:

$$
q_g
$$

machine insertion configuration.

We seek:

$$
q(s)
$$

such that:

$$
q(s)\in\mathcal C_{\text{free}}
$$

for:

$$
0\le s\le1
$$

The collision model must include:

- robot links;
- gripper;
- workpiece;
- conveyor;
- machine enclosure;
- fixtures.

---

# 186–192 min — Why the Workpiece Must Be Included

This is important.

If the planner checks only robot-link collision, the arm may be collision-free while the carried workpiece hits the machine.

Therefore the moving geometry is:

$$
\boxed{
\text{Robot}
+
\text{Tool}
+
\text{Payload}
}
$$

The collision model should change when the robot grips or releases a workpiece.

This is a practical planning detail often overlooked in simple demonstrations.

---

# 192–198 min — Planner Selection

For a six-axis manipulator with one planning query at a time, a sampling-based method such as RRT-Connect can be suitable.

Conceptually:

1. start tree at $q_s$;
2. goal tree at $q_g$;
3. sample C-space;
4. extend both trees;
5. collision-check edges;
6. connect trees if possible.

Then smooth the resulting path.

The initial RRT path is not necessarily suitable for direct execution.

---

# 198–204 min — Path Cost

Among several feasible paths, we may minimize:

$$
J
=
w_1L
+
w_2J_{\text{clear}}
+
w_3J_{\text{sing}}
+
w_4J_{\text{joint}}
$$

where:

$$
L
=
\int_0^1
\left\|
\frac{dq}{ds}
\right\|ds
$$

measures path length.

Clearance cost penalizes obstacle proximity.

Singularity cost penalizes low manipulability.

Joint-limit cost penalizes proximity to mechanical limits.

This makes the path more practical.

---

# 204–210 min — Path Smoothing

Suppose the planner returns waypoints:

$$
q_0,q_1,\ldots,q_N
$$

We can remove unnecessary waypoints by shortcutting.

Choose:

$$
q_i,\ q_j
$$

and test direct interpolation:

$$
q(\alpha)
=
(1-\alpha)q_i+\alpha q_j
$$

If collision-free, remove intermediate points.

Repeat.

This can significantly reduce path length and unnecessary joint motion.

---

# 210–216 min — Step 17: Trajectory Planning

Now assign time.

Suppose the final path is:

$$
q=q(s)
$$

We choose:

$$
s=s(t)
$$

so:

$$
\boxed{
q(t)=q(s(t))
}
$$

Then:

$$
\dot q
=
q'(s)\dot s
$$

and:

$$
\ddot q
=
q''(s)\dot s^2
+
q'(s)\ddot s
$$

The time law must respect velocity and acceleration limits.

---

# 216–222 min — Joint Velocity Limits

For each joint:

$$
|\dot q_i|
\le
\dot q_{i,\max}
$$

Since:

$$
\dot q_i
=
q_i'(s)\dot s
$$

we need:

$$
\dot s
\le
\frac{\dot q_{i,\max}}
{|q_i'(s)|}
$$

for every joint.

The most restrictive joint determines the allowable path speed.

So even if five joints can move faster, one slow joint may limit the entire synchronized motion.

---

# 222–228 min — Torque Feasibility

We also need:

$$
|\tau_i(t)|
\le
\tau_{i,\max}
$$

Using:

$$
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
$$

we can simulate the trajectory before execution.

If joint 2 exceeds peak torque, possible solutions include:

- longer motion time;
- reduced acceleration;
- different path;
- larger actuator.

This is where trajectory planning and actuator design interact directly.

---

# 228–234 min — S-Curve Selection

Because we are moving a 20 kg part, abrupt acceleration changes are undesirable.

So we may choose jerk-limited S-curve motion.

We impose:

$$
|j_i|
=
|\dddot q_i|
\le
j_{i,\max}
$$

This reduces:

- gearbox shock;
- payload vibration;
- gripper load variation.

For industrial handling, S-curves are often preferable to abrupt acceleration profiles.

---

# 234–240 min — Step 18: Control Architecture

We now select the controller.

A practical architecture may use:

- current loop inside drive;
- velocity loop inside drive;
- high-level position control in main controller;
- gravity/feedforward compensation.

For example:

$$
\boxed{
\tau
=
g(q)
+
K_pe
+
K_d\dot e
+
\tau_{ff}
}
$$

where:

$$
\tau_{ff}
=
M(q)\ddot q_d
+
C(q,\dot q)\dot q_d
$$

approximately.

This combines model-based prediction and feedback.

---

# 240–246 min — Why Not Use Only Independent Joint Control?

Independent joint control could work.

But for a 20 kg payload at high speed, coupling and gravity are significant.

So adding model-based feedforward can reduce tracking error.

The practical design might still retain diagonal feedback gains:

$$
K_p=\operatorname{diag}(K_{p1},\ldots,K_{p6})
$$

$$
K_d=\operatorname{diag}(K_{d1},\ldots,K_{d6})
$$

while using the full dynamic model for feedforward.

This is a useful compromise between simplicity and performance.

---

# 246–252 min — Step 19: Payload Model

When the robot grips the 20 kg workpiece, the dynamic model changes.

Therefore the controller should update payload parameters.

Before gripping:

$$
m_p=5\text{ kg}
$$

for tool only.

After gripping:

$$
m_p=25\text{ kg}
$$

for tool plus workpiece.

Then:

$$
M(q)
$$

and:

$$
g(q)
$$

must be updated accordingly.

Otherwise gravity and acceleration compensation will be inaccurate.

---

# 252–258 min — Payload Detection

How do we know the part has actually been picked up?

Possible methods include:

- gripper switch;
- force sensor;
- motor current;
- vision.

A robust system may combine signals.

For example:

$$
\text{Gripper closed}
$$

and:

$$
F_z>F_{\text{min}}
$$

may confirm payload presence.

If the robot assumes a payload that is not actually present, the motion model becomes inaccurate.

---

# 258–264 min — Step 20: Force-Aware Insertion

When placing the component into the CNC fixture, pure position control may cause jamming if alignment is slightly imperfect.

We can use compliant insertion.

For example:

- tangential alignment: position control;
- insertion direction: force-limited motion.

Desired insertion force:

$$
F_d=80\text{ N}
$$

We may use impedance behavior:

$$
M_d\ddot e
+
D_d\dot e
+
K_de
=
F_{\text{ext}}
$$

This allows small alignment error to be absorbed compliantly.

---

# 264–270 min — Hybrid Control at the Fixture

Suppose insertion direction is local $z$.

Then:

$$
F_z\rightarrow F_{z,d}
$$

while:

$$
x\rightarrow x_d
$$

$$
y\rightarrow y_d
$$

and orientation remains controlled.

This is a hybrid motion/force task.

This demonstrates how Chapter 5 directly enters real robot implementation.

---

# 270–276 min — Step 21: Servo Cycle

Suppose the real-time servo period is:

$$
T_s=1\text{ ms}
$$

At each cycle:

1. receive encoder data;
2. compute $q$;
3. estimate $\dot q$;
4. obtain $q_d,\dot q_d,\ddot q_d$;
5. compute tracking error;
6. compute feedforward;
7. compute feedback;
8. apply torque limits;
9. send commands to drives;
10. update diagnostics.

This is the heart of the real robot controller.

---

# 276–282 min — Position Error Monitoring

For each joint:

$$
e_i=q_{d,i}-q_i
$$

Suppose acceptable following-error threshold is:

$$
|e_i|
<
e_{i,\max}
$$

If:

$$
|e_i|
>
e_{i,\max}
$$

the robot may have:

- hit an obstacle;
- saturated the motor;
- lost drive synchronization.

The controller should initiate an appropriate protective response.

---

# 282–288 min — Torque Residual Monitoring

Predicted torque:

$$
\tau_{\text{model}}
=
M(q)\ddot q+C(q,\dot q)\dot q+g(q)
$$

Measured motor torque estimate:

$$
\tau_{\text{meas}}
$$

Define:

$$
\boxed{
r_\tau
=
\tau_{\text{meas}}
-
\tau_{\text{model}}
}
$$

During normal motion, residual should remain within expected bounds.

A sudden large residual may indicate collision.

A slow increase may indicate friction or wear.

Thus the same signal supports both safety and maintenance.

---

# 288–294 min — Step 22: Safety Architecture

Our machine-loading robot operates near a CNC machine.

The cell may include:

- fixed guarding;
- interlocked access door;
- emergency stop;
- safety-rated drive functions;
- mechanical brakes on gravity axes.

We should design safety independently from ordinary application software where required.

The robot should not rely solely on:

```text
if emergency == true:
    stop()
```

inside normal program logic.

Safety needs its own architecture.

---

# 294–300 min — Protective Zone

Suppose an access door is opened.

The safety system initiates a protective stop.

For a gravity-loaded axis, sequence may include:

1. controlled deceleration;
2. zero-speed monitoring;
3. brake engagement;
4. torque disable.

The precise architecture depends on risk assessment and hardware capability.

The important point is to define the behavior explicitly.

---

# 300–306 min — Safe Startup Logic

A reasonable startup sequence is:

1. control power on;
2. safety self-check;
3. communication check;
4. encoder validation;
5. read absolute positions;
6. verify robot is inside valid joint ranges;
7. enable drives;
8. establish servo torque;
9. release brakes;
10. enter ready state.

Only then should automatic motion be permitted.

---

# 306–312 min — Step 23: TCP Calibration

The gripper TCP must be accurately known.

Suppose flange-to-TCP offset is:

$$
p_T^F
=
\begin{bmatrix}
x_T\\y_T\\z_T
\end{bmatrix}
$$

We can calibrate it by touching the same fixed point from several orientations.

For pose $k$:

$$
p_P^B
=
R_F^{B(k)}p_T^F
+
p_F^{B(k)}
$$

Collect multiple equations and solve least squares.

Accurate TCP calibration is critical for machine insertion.

---

# 312–318 min — Base and Fixture Calibration

We also calibrate:

$$
{}^BT_M
$$

the machine fixture pose relative to the robot base.

Then the desired loading pose can be programmed in machine coordinates.

If the machine moves slightly during maintenance, we recalibrate:

$$
{}^BT_M
$$

without changing the entire robot program.

This greatly improves maintainability.

---

# 318–324 min — Vision Calibration

If a camera detects workpieces on the conveyor, we need:

$$
{}^BT_C
$$

or an equivalent camera-to-robot transformation.

A hand-eye calibration relationship can be written:

$$
AX=XB
$$

where $X$ is the unknown camera-to-robot transformation.

Poor camera calibration produces pickup error even if the robot itself is perfectly calibrated.

---

# 324–330 min — Step 24: Accuracy Budget

Let us construct a simplified error budget.

Suppose:

- robot geometric error: $0.4\text{ mm}$;
- TCP calibration error: $0.2\text{ mm}$;
- camera localization error: $0.5\text{ mm}$;
- fixture error: $0.3\text{ mm}$.

If errors are independent, a rough RSS estimate is:

$$
e_{\text{RSS}}
=
\sqrt{
0.4^2+
0.2^2+
0.5^2+
0.3^2
}
$$

$$
=
\sqrt{0.16+0.04+0.25+0.09}
$$

$$
=
\sqrt{0.54}
$$

$$
\boxed{
e_{\text{RSS}}\approx0.735\text{ mm}
}
$$

This gives a first estimate of system-level positioning uncertainty.

---

# 330–336 min — Why Error Budget Matters

Suppose the machine fixture requires insertion accuracy:

$$
\pm0.2\text{ mm}
$$

but system uncertainty is approximately:

$$
0.7\text{ mm}
$$

Then simply tuning the servo harder will not solve the problem.

We need other measures such as:

- better camera calibration;
- better fixture localization;
- mechanical compliance;
- search strategy.

This is a key engineering lesson:

$$
\boxed{
\text{Servo Accuracy}
\neq
\text{System Accuracy}
}
$$

---

# 336–342 min — Step 25: Compliance Strategy

If insertion tolerance is tighter than global positioning accuracy, one solution is local compliant search.

For example:

1. move to nominal insertion pose;
2. contact fixture;
3. reduce lateral stiffness;
4. use small search motion;
5. detect insertion;
6. complete placement.

This is often more practical than demanding extremely high absolute robot accuracy.

Good system design uses mechanics and control together.

---

# 342–348 min — Step 26: Cycle-Time Calculation

Suppose one cycle consists of:

- approach pickup: 1.2 s;
- grip: 0.5 s;
- lift: 0.8 s;
- transfer: 2.5 s;
- insertion: 1.0 s;
- release: 0.4 s;
- return: 2.0 s.

Total:

$$
T_{\text{cycle}}
=
1.2+0.5+0.8+2.5+1.0+0.4+2.0
$$

$$
\boxed{
T_{\text{cycle}}=8.4\text{ s}
}
$$

If production requires 7 s, the design does not meet the requirement.

Then we must optimize.

---

# 348–354 min — Cycle-Time Optimization

Possible improvements include:

- shorten paths;
- increase acceleration where torque margin exists;
- blend intermediate points;
- overlap gripper actuation with motion;
- improve machine handshake timing.

But faster motion increases:

- motor torque;
- structural vibration;
- gripper load.

So cycle-time optimization is a multi-disciplinary problem.

---

# 354–360 min — Energy Consideration

Suppose two different paths have similar cycle time.

One may require much more acceleration.

A cost function could include energy:

$$
J
=
w_TT
+
w_E
\int_0^T
\tau^T\dot q\,dt
$$

The exact electrical energy model is more complicated because regenerative energy matters, but the principle is useful.

A good production robot can be optimized not only for time but also for energy and wear.

---

# 360–366 min — Step 27: Reliability Design

Now consider component reliability.

Critical parts include:

- joint 2 brake;
- encoders;
- servo drives;
- gripper;
- communication network.

We should ask for each:

1. What happens if it fails?
2. Can failure be detected?
3. What is the safe response?
4. How difficult is repair?

For example, a gripper sensor failure should not automatically be interpreted as successful pickup.

---

# 366–372 min — Gripper Failure Logic

Suppose the command is:

$$
\text{Close Gripper}
$$

Expected feedback:

$$
\text{Part Present}=1
$$

If after a timeout:

$$
\text{Part Present}=0
$$

the robot should not proceed to full-speed transfer.

Instead it may:

- retry;
- release;
- move to inspection position;
- raise a fault.

This illustrates that robust task logic is part of robot design.

---

# 372–378 min — Communication Fault Logic

Suppose communication with the CNC machine is lost.

Should the robot still insert the part?

No.

The task state machine should require handshake conditions such as:

$$
\text{MachineReady}=1
$$

$$
\text{DoorOpen}=1
$$

$$
\text{ChuckReady}=1
$$

before entering the machine.

Interlocking prevents inconsistent machine states.

---

# 378–384 min — Step 28: Diagnostic Data

During operation, we log:

$$
q_d,\ q
$$

$$
\dot q
$$

$$
\tau_d
$$

$$
i
$$

$$
T_{\text{motor}}
$$

$$
r_\tau
$$

$$
\text{fault states}
$$

This allows us to monitor both control performance and mechanical health.

For example, rising current for the same trajectory may indicate increasing friction.

---

# 384–390 min — Predictive Maintenance Example

Suppose joint 2 normally requires peak current:

$$
I_{\text{peak}}=12\text{ A}
$$

for a standard cycle.

After several months:

$$
I_{\text{peak}}=15\text{ A}
$$

while payload and trajectory are unchanged.

Possible causes include:

- gearbox friction;
- brake drag;
- bearing wear.

This should trigger investigation before a complete failure occurs.

---

# 390–396 min — Step 29: Commissioning Plan

Commissioning should proceed in stages.

### Stage 1

Mechanical inspection.

### Stage 2

Electrical verification.

### Stage 3

Sensor validation.

### Stage 4

Single-joint low-speed testing.

### Stage 5

Servo tuning.

### Stage 6

Kinematic calibration.

### Stage 7

Multi-axis low-speed motion.

### Stage 8

Collision-model validation.

### Stage 9

Payload testing.

### Stage 10

Full production cycle.

Never start with maximum speed.

---

# 396–402 min — Single-Axis Test

For joint 2, command a small motion:

$$
\Delta q=5^\circ
$$

at low speed.

Verify:

- motor direction;
- encoder sign;
- brake release;
- current response;
- following error.

If positive command creates negative measured motion, sign configuration is wrong.

This must be corrected before higher-energy testing.

---

# 402–408 min — Gravity Compensation Test

At a static configuration:

$$
\dot q=0
$$

$$
\ddot q=0
$$

the required torque should approximately satisfy:

$$
\boxed{
\tau=g(q)
}
$$

Compare predicted and measured holding torque.

If the predicted shoulder torque is:

$$
800\text{ N m}
$$

but measured value corresponds to only 500 N·m, the model or payload parameters may be wrong.

This is one of the most useful model checks.

---

# 408–414 min — Kinematics Validation

Choose several configurations:

$$
q^{(1)},q^{(2)},\ldots
$$

Calculate:

$$
T^{(k)}=f(q^{(k)})
$$

Measure the physical tool position.

Compare:

$$
e_p^{(k)}
=
p_{\text{meas}}^{(k)}
-
p_{\text{model}}^{(k)}
$$

If the error is systematic, likely causes include:

- joint zero offsets;
- link dimensions;
- TCP error.

This guides calibration.

---

# 414–420 min — Jacobian Validation

Check:

$$
\Delta x
\approx
J(q)\Delta q
$$

Numerically:

$$
J_i
\approx
\frac{
f(q+\epsilon e_i)-f(q)
}{\epsilon}
$$

Compare analytical and numerical Jacobians.

This can reveal:

- sign errors;
- frame mistakes;
- DH-convention mistakes.

For robot software, this is a very important unit test.

---

# 420–426 min — Trajectory Validation

Run a slow trajectory and log:

$$
q_d(t)
$$

and:

$$
q(t)
$$

Compute RMS tracking error:

$$
\boxed{
e_{\text{RMS}}
=
\sqrt{
\frac{1}{T}
\int_0^T
\|q_d-q\|^2dt
}
}
$$

Then gradually increase speed and payload.

Do not evaluate only final positioning.

Dynamic tracking matters during the entire motion.

---

# 426–432 min — Cartesian Path Validation

Command the tool to follow a straight Cartesian segment.

Measure the actual path.

A useful contour error is the shortest distance from actual TCP to desired path.

Joint errors can cancel or amplify in Cartesian space.

Therefore both joint-space and task-space accuracy should be measured.

---

# 432–438 min — Payload Validation

Test at:

- no payload;
- nominal payload;
- maximum payload.

Observe:

- tracking error;
- motor current;
- thermal rise;
- vibration.

The maximum-payload case should not be assumed from simulation alone.

Real validation is necessary.

---

# 438–444 min — Emergency and Protective Stop Tests

Test safety functions deliberately under controlled conditions.

Verify:

- emergency stop;
- guard-door interlock;
- brake engagement;
- communication-loss reaction;
- safe state after fault.

A safety circuit is not complete merely because it is wired.

Its behavior must be verified.

---

# 444–450 min — Endurance Test

Suppose production requires:

$$
4000\text{ cycles/day}
$$

A short demonstration of ten cycles is insufficient.

An endurance test should monitor:

- motor temperature;
- gearbox temperature;
- communication errors;
- following error;
- gripper performance;
- cable behavior.

Some failures appear only after repeated operation.

---

# 450–456 min — Acceptance Criteria

Before testing, define measurable criteria.

For example:

$$
T_{\text{cycle}}\le8.5\text{ s}
$$

$$
e_{\text{TCP,max}}\le1.0\text{ mm}
$$

$$
e_{q,\text{RMS}}\le0.1^\circ
$$

$$
T_{\text{motor}}\le T_{\text{rated}}
$$

and no unplanned protective stops during the defined endurance test.

Without acceptance criteria, project completion becomes subjective.

---

# 456–462 min — System-Level Trade-Offs

Now let us consider trade-offs.

If we increase speed:

$$
\dot q\uparrow
$$

then cycle time improves.

But:

$$
\tau\uparrow
$$

and vibration may increase.

If we increase gearbox ratio:

$$
N\uparrow
$$

motor torque requirement decreases.

But maximum joint speed and backdrivability may decrease.

If we increase servo gain:

$$
K_p\uparrow
$$

tracking improves initially.

But structural resonance may be excited.

Robot design is therefore a multi-objective optimization problem.

---

# 462–468 min — Multi-Objective Design Formulation

We might write:

$$
\boxed{
J
=
w_1J_{\text{cost}}
+
w_2J_{\text{cycle}}
+
w_3J_{\text{energy}}
+
w_4J_{\text{accuracy}}
+
w_5J_{\text{reliability}}
}
$$

subject to:

$$
\tau_i\le\tau_{i,\max}
$$

$$
\dot q_i\le\dot q_{i,\max}
$$

$$
q\in\mathcal C_{\text{free}}
$$

$$
T_{\text{motor}}\le T_{\max}
$$

and safety constraints.

This mathematical viewpoint reflects real engineering decision-making.

---

# 468–474 min — What If the Robot Fails the Accuracy Requirement?

Suppose testing gives:

$$
e_{\text{TCP}}=1.8\text{ mm}
$$

but specification requires:

$$
1.0\text{ mm}
$$

Do not immediately increase feedback gain.

First determine the source.

Possible contributors:

- calibration;
- gearbox compliance;
- camera error;
- fixture error;
- servo tracking.

Use an error budget and diagnostic tests.

The correct solution depends on the dominant error source.

---

# 474–480 min — What If the Robot Fails Cycle Time?

Suppose cycle is:

$$
9.5\text{ s}
$$

but target is:

$$
8.5\text{ s}
$$

Possible improvements:

- path shortening;
- blending;
- higher acceleration;
- concurrent gripper operation;
- better task sequencing.

But each must be checked against:

- torque;
- jerk;
- safety;
- vibration.

Optimization should be systematic rather than simply "increase speed."

---

# 480–486 min — What If Joint 2 Overheats?

Suppose joint 2 motor reaches excessive temperature.

Possible causes:

- RMS torque too high;
- poor cooling;
- wrong gear ratio;
- excessive friction;
- too aggressive acceleration.

Solutions may include:

- larger motor;
- higher reduction;
- counterbalance;
- slower duty cycle;
- better cooling;
- lower-friction transmission.

This shows how one test result can influence mechanical, electrical, and software design.

---

# 486–492 min — Counterbalance Option

For a heavily gravity-loaded shoulder joint, we could add:

- spring counterbalance;
- gas spring;
- counterweight.

If counterbalance torque is:

$$
\tau_c(q)
$$

then motor torque becomes approximately:

$$
\boxed{
\tau_m
\propto
g(q)-\tau_c(q)
}
$$

This can reduce:

- continuous motor torque;
- heating;
- holding-energy consumption.

But it adds mechanical complexity.

Again, there is a trade-off.

---

# 492–498 min — Digital Twin Use

Before changing hardware, use simulation.

The digital model includes:

- geometry;
- mass properties;
- actuators;
- trajectories.

We can predict:

$$
q(t),\quad
\tau(t),\quad
T_{\text{cycle}}
$$

Then compare simulation against measured data.

Large mismatch indicates model deficiencies.

This supports iterative design improvement.

---

# 498–504 min — Hardware-in-the-Loop

Before enabling the physical robot, the real controller can run against a simulated robot.

This allows testing of:

- state machine;
- trajectory execution;
- fault handling;
- communication.

This is especially valuable for verifying software before first motion.

The physical robot is then introduced only after the controller behaves correctly in simulation.

---

# 504–510 min — Design Review Checklist

At design review, ask:

### Mechanism

Does workspace satisfy all poses?

### Kinematics

Are all task poses reachable without singularity?

### Dynamics

Are torque and speed within actuator limits?

### Planning

Are collision-free paths available?

### Control

Can tracking requirements be achieved?

### Electrical

Can drives and power supply support peak demand?

### Safety

Are hazards mitigated?

### Maintenance

Can critical components be serviced efficiently?

This is system engineering.

---

# 510–516 min — Traceability from Requirement to Test

Each design requirement should have a verification method.

Example:

Requirement:

$$
\text{Payload}=20\text{ kg}
$$

Verification:

Maximum-payload endurance test.

Requirement:

$$
\text{TCP error}<1\text{ mm}
$$

Verification:

External metrology test.

Requirement:

$$
T_{\text{cycle}}<8.5\text{ s}
$$

Verification:

Timed production cycle.

This is called requirements traceability.

---

# 516–522 min — Why Traceability Matters

Without traceability, a project may finish with many impressive features but still fail the original task.

Good engineering connects:

$$
\boxed{
\text{Requirement}
\rightarrow
\text{Design Decision}
\rightarrow
\text{Verification Test}
}
$$

Every important requirement should have a corresponding test.

This also makes design reviews much more objective.

---

# 522–528 min — Complete Data Flow

Let us now trace one production cycle through the information system.

Sensor detects workpiece.

Then:

$$
\text{Workpiece Pose}
$$

is estimated.

Then:

$$
\text{Task Planner}
$$

selects pickup.

Then:

$$
\text{IK}
$$

generates candidate joint targets.

Then:

$$
\text{Path Planner}
$$

generates collision-free path.

Then:

$$
\text{Trajectory Generator}
$$

assigns timing.

Then:

$$
\text{Controller}
$$

generates joint commands.

Then:

$$
\text{Servo Drives}
$$

generate motor current.

The robot moves.

Sensors verify success.

That is the full information chain.

---

# 528–534 min — Complete Energy Flow

There is also a physical energy chain.

Electrical supply:

$$
\rightarrow
\text{Servo Drive}
$$

$$
\rightarrow
\text{Motor}
$$

$$
\rightarrow
\text{Reducer}
$$

$$
\rightarrow
\text{Joint Torque}
$$

$$
\rightarrow
\text{Robot Motion}
$$

During deceleration:

$$
\text{Mechanical Energy}
\rightarrow
\text{Motor}
\rightarrow
\text{DC Bus}
$$

possibly returning energy.

Robot implementation is simultaneously an information system and an energy-conversion system.

---

# 534–540 min — Complete Error Flow

We should also trace errors.

Suppose the camera has error:

$$
\Delta x_c
$$

TCP calibration has error:

$$
\Delta x_T
$$

robot geometry has error:

$$
\Delta x_g
$$

servo tracking has error:

$$
\Delta x_s
$$

Then final positioning error is influenced by all of them.

So the complete system error is not one single number from one subsystem.

This is why system-level validation is necessary.

---

# 540–546 min — Main Lessons from the Case Study

Let us summarize what this case study teaches us.

A robot cannot be designed successfully by doing the following independently:

- mechanical engineer chooses mechanism;
- electrical engineer chooses motors;
- software engineer writes controller.

Instead, design choices are coupled.

For example:

$$
\text{Link Length}
\rightarrow
\text{Torque}
\rightarrow
\text{Motor Size}
\rightarrow
\text{Mass}
\rightarrow
\text{Torque Again}
$$

This creates an iterative design loop.

---

# 546–552 min — Iterative Robot Design

A realistic development cycle is:

$$
\boxed{
\text{Requirements}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Concept Design}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Model}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Simulate}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Prototype}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Test}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Improve}
}
$$

Then repeat.

Robotics development is iterative, not perfectly linear.

---

# 552–558 min — Final Integration Formula

If I wanted to summarize the entire course in one conceptual equation, I would write:

$$
\boxed{
\text{Useful Robot}
=
\text{Mechanics}
\times
\text{Kinematics}
\times
\text{Dynamics}
\times
\text{Planning}
\times
\text{Control}
\times
\text{Implementation}
}
$$

Why multiplication rather than addition?

Because if any one term approaches zero, the practical system quality collapses.

Excellent control cannot rescue a mechanically impossible design.

Excellent mechanics cannot rescue incorrect kinematics.

Excellent planning cannot rescue an unsafe implementation.

Every layer matters.

---

# 558–565 min — Final Summary

Let us collect the most important equations used throughout our case study.

Forward kinematics:

$$
\boxed{
T=f(q)
}
$$

Inverse kinematics:

$$
\boxed{
q=f^{-1}(T_d)
}
$$

Velocity kinematics:

$$
\boxed{
\dot x=J(q)\dot q
}
$$

Robot dynamics:

$$
\boxed{
\tau
=
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
}
$$

Motor torque:

$$
\boxed{
\tau_m=K_ti
}
$$

Reducer torque:

$$
\boxed{
\tau_j\approx\eta N\tau_m
}
$$

Reflected inertia:

$$
\boxed{
J_{L,m}
=
\frac{J_L}{N^2}
}
$$

Path planning:

$$
\boxed{
q(s)\in\mathcal C_{\text{free}}
}
$$

Trajectory:

$$
\boxed{
q(t)=q(s(t))
}
$$

Tracking error:

$$
\boxed{
e=q_d-q
}
$$

Force mapping:

$$
\boxed{
\tau=J^TF
}
$$

These equations are not isolated formulas.

Together, they describe a complete robot.

---

# 565–572 min — Review Questions

Please review these questions:

1. Why should robot design begin from the task rather than the motor?
2. Why is a six-axis articulated robot suitable for machine loading?
3. Why are six degrees of freedom required for arbitrary tool pose?
4. How should preliminary link dimensions be selected?
5. Why is maximum reach alone insufficient to verify workspace?
6. Why must orientation be included in task-pose definition?
7. What coordinate frames are needed in a complete workcell?
8. Why can a six-axis robot have several IK solutions?
9. How should the best IK branch be selected?
10. Why should singularity margin be considered during planning?
11. What does manipulability measure?
12. How is static shoulder torque estimated?
13. Why must dynamic torque be added to gravity torque?
14. How does gearbox ratio reduce required motor torque?
15. Why must both continuous and peak motor torque be checked?
16. How is maximum motor speed related to joint speed and reduction ratio?
17. What is reflected inertia?
18. Why does inertia ratio affect servo design?
19. Why does a gravity-loaded joint need a holding brake?
20. Why does very high encoder resolution not guarantee high TCP accuracy?
21. When is a joint-side encoder useful?
22. Why should structural stiffness be considered during robot design?
23. How do natural frequencies affect servo tuning?
24. What sensors are needed for this machine-loading example?
25. How is the required gripper clamping force estimated?
26. Why must dynamic acceleration be considered in gripper design?
27. Why must the payload geometry be included in collision checking?
28. Why is a raw RRT path usually post-processed?
29. How do velocity limits constrain path speed?
30. Why should torque feasibility be checked before execution?
31. Why are jerk-limited trajectories useful for heavy payloads?
32. Why can model-based feedforward improve high-speed tracking?
33. Why must the payload model change after gripping a workpiece?
34. How can grip success be verified?
35. Why is compliant control useful during machine insertion?
36. What signals should the real-time servo loop process?
37. What is following-error monitoring?
38. What is a torque residual?
39. Why should the safety architecture be separated from ordinary task software?
40. Why are TCP, base, and camera calibration all necessary?
41. What is an error budget?
42. Why can system accuracy be much worse than servo accuracy?
43. How can compliance compensate for limited absolute accuracy?
44. How is production cycle time calculated?
45. Why can reducing cycle time increase mechanical stress?
46. What diagnostic signals are useful for predictive maintenance?
47. Why should commissioning proceed gradually?
48. How is a gravity model validated?
49. Why should acceptance criteria be defined before testing?
50. Why is requirements traceability important?

This case study completes the integration of the entire course. The conceptual progression is now:

$$
\boxed{
\text{Task}
\rightarrow
\text{Mechanism}
\rightarrow
\text{Kinematics}
\rightarrow
\text{Dynamics}
\rightarrow
\text{Planning}
\rightarrow
\text{Control}
\rightarrow
\text{Hardware/Software}
\rightarrow
\text{Safety}
\rightarrow
\text{Calibration}
\rightarrow
\text{Validation}
}
$$

That is the complete engineering path from an idea for a robot to a commissioned robotic system.

## Prompt:
9/26/2026, 4:02:52 AM

next question, in more detail.

## Response:
9/26/2026, 4:02:58 AM

# Section 6-6. Robot Programming, Simulation, Digital Twin, and Industrial Deployment

## Lecture duration: approximately 70 minutes

Good morning, everyone.

In the previous section, we integrated the complete design process of a six-axis industrial robot, from requirements and mechanism selection all the way through dynamics, actuator sizing, planning, control, calibration, commissioning, and acceptance testing.

Today, we focus on the final step that transforms a technically functional robot into a practical production system:

# Robot Programming, Simulation, Digital Twin, and Industrial Deployment

The central question is:

> Once the robot hardware and control system are ready, how do we program tasks, verify them safely, integrate them with other machines, simulate production, deploy updates, and operate the robot reliably in a real factory?

This section is especially important because industrial robotics is not simply about making a robot move.

The robot must become part of a larger system.

That system may contain:

- CNC machines;
- conveyors;
- vision;
- PLCs;
- databases;
- safety controllers;
- production-management software;
- human operators.

Therefore, today's architecture is:

$$
\boxed{
\text{Robot}
+
\text{Programming}
+
\text{Simulation}
+
\text{Machine Integration}
+
\text{Digital Twin}
+
\text{Deployment}
}
$$

---

# 0–6 min — Learning Objectives

By the end of this lecture, you should understand:

1. online and offline robot programming;
2. joint, linear, and circular motion commands;
3. point teaching and coordinate frames;
4. speed, acceleration, blending, and termination conditions;
5. robot task state machines;
6. PLC and machine handshaking;
7. vision-guided programming;
8. offline simulation;
9. collision checking;
10. cycle-time simulation;
11. digital twins;
12. virtual commissioning;
13. hardware-in-the-loop testing;
14. production deployment;
15. version control and rollback;
16. industrial diagnostics and optimization.

---

# 6–12 min — What Is Robot Programming?

Let us begin with a basic definition.

Robot programming means specifying:

- what task the robot should perform;
- where it should move;
- how it should move;
- under what conditions it should act.

At the most basic level, a robot program contains commands such as:

$$
\boxed{
\text{Move to Pose A}
}
$$

then:

$$
\boxed{
\text{Close Gripper}
}
$$

then:

$$
\boxed{
\text{Move to Pose B}
}
$$

then:

$$
\boxed{
\text{Open Gripper}
}
$$

But behind these simple instructions are:

- coordinate transformations;
- inverse kinematics;
- trajectory generation;
- servo execution;
- safety supervision.

So a programming language hides a great deal of robot mathematics.

---

# 12–18 min — Levels of Robot Programming

Robot programming can occur at several levels.

### Joint level

Specify:

$$
q_d
$$

directly.

### Cartesian motion level

Specify:

$$
T_d
$$

or:

$$
p_d,\ R_d
$$

### Task level

Specify operations such as:

- pick;
- insert;
- weld.

### Cell level

Coordinate robot actions with:

- machine;
- conveyor;
- vision;
- safety system.

A higher-level programming system automatically handles more lower-level details.

---

# 18–24 min — Teaching by Pendant

A traditional industrial method is online teaching.

The operator uses a teach pendant to move the robot manually.

At important positions, the controller stores:

$$
q^{(1)}
$$

$$
q^{(2)}
$$

$$
q^{(3)}
$$

or corresponding Cartesian poses.

Then a program links these taught poses.

Advantages include:

- intuitive;
- direct interaction with actual workcell;
- simple for small tasks.

Disadvantages include:

- robot production must often stop during programming;
- accuracy depends on teaching skill;
- difficult for complex geometry.

---

# 24–30 min — Joint Motion Command

A joint-interpolated motion moves from:

$$
q_s
$$

to:

$$
q_g
$$

with synchronized joint trajectories.

The end-effector path is not necessarily straight.

For example:

$$
q_i(t)
=
q_{i,s}
+
s(t)
(q_{i,g}-q_{i,s})
$$

where:

$$
0\le s(t)\le1
$$

This type of move is usually efficient for repositioning because it minimizes restrictions on Cartesian path geometry.

It is commonly used for:

- approach;
- retract;
- transfer motions.

---

# 30–36 min — Linear Cartesian Motion

Sometimes the tool must travel along a straight line.

Then:

$$
\boxed{
p(s)
=
p_0+s(p_f-p_0)
}
$$

with appropriate orientation interpolation.

The controller solves inverse kinematics continuously along the line.

This is useful for:

- insertion;
- welding;
- dispensing;
- cutting.

A linear move usually requires more computational and kinematic care than a joint move.

---

# 36–42 min — Circular Motion

Some tasks require circular motion.

Suppose three points define an arc:

$$
P_1,\quad P_2,\quad P_3
$$

The controller constructs the circle passing through them.

Then the TCP follows the arc.

Circular interpolation is useful for:

- arc welding;
- polishing curved geometry;
- machining-like processes.

Again, joint coordinates must be generated continuously from the Cartesian trajectory.

---

# 42–48 min — Motion Type Selection

A practical robot program should choose motion type intelligently.

Use joint motion when:

- exact TCP path is not important;
- speed is more important.

Use linear motion when:

- tool path geometry matters.

Use circular motion when:

- arc geometry matters.

So:

$$
\boxed{
\text{Motion Command Type}
}
$$

should be chosen according to process requirements, not habit.

---

# 48–54 min — Speed Command

A robot command may specify speed in different ways.

For joint motion:

$$
\dot q_{\max}
$$

may be specified.

For Cartesian motion:

$$
v_{\text{TCP}}
$$

may be specified in:

$$
\text{mm/s}
$$

However, Cartesian speed must still satisfy individual joint limits.

From:

$$
\dot x=J\dot q
$$

we see that a moderate Cartesian speed can demand a large joint speed near singularity.

Therefore the controller must check feasibility continuously.

---

# 54–60 min — Acceleration and Jerk

Industrial robot programming often exposes velocity directly but may hide acceleration and jerk settings.

Nevertheless, they strongly affect performance.

We have:

$$
a=\dot v
$$

and:

$$
j=\dot a
$$

High acceleration reduces cycle time but increases:

- torque;
- vibration;
- gripper load.

High jerk produces more shock.

Therefore motion parameters should be tuned for:

$$
\boxed{
\text{Speed}
+
\text{Accuracy}
+
\text{Mechanical Life}
}
$$

---

# 60–66 min — Exact Stop vs Blending

Suppose the robot follows:

$$
P_1\rightarrow P_2\rightarrow P_3
$$

Should it stop exactly at $P_2$?

If yes:

$$
\dot x(P_2)=0
$$

This gives high waypoint accuracy but increases cycle time.

If blending is allowed, the robot rounds the corner.

Then:

$$
\dot x(P_2)\neq0
$$

and motion remains smoother.

This creates the trade-off:

$$
\boxed{
\text{Exact Path Point}
\leftrightarrow
\text{Higher Speed and Smoothness}
}
$$

---

# 66–72 min — Blending Radius

Suppose the robot can deviate from a programmed waypoint by:

$$
r_b
$$

Then a larger:

$$
r_b
$$

permits more aggressive blending.

A small blending radius preserves path accuracy but gives less speed improvement.

For process points such as final insertion position, blending may be inappropriate.

For intermediate transfer points, blending can substantially reduce cycle time.

---

# 72–78 min — Program Structure

A well-designed robot program should not be one enormous sequence.

Instead, divide it into functions.

For example:

```text
Initialize
CheckMachine
PickPart
VerifyGrip
TransferToMachine
InsertPart
ReleasePart
Retract
ReturnHome
```

This modular structure improves:

- readability;
- testing;
- fault recovery.

Even though the specific programming syntax varies across robot brands, the software-engineering principle is universal.

---

# 78–84 min — Variables and Parameters

Important values should be parameters, not hard-coded repeatedly.

For example:

$$
v_{\text{transfer}}
$$

$$
v_{\text{insert}}
$$

$$
F_{\text{grip}}
$$

$$
T_{\text{timeout}}
$$

If a process engineer wants to change insertion speed, one parameter should be modified rather than many motion commands.

This reduces programming errors.

---

# 84–90 min — State Machine Programming

A machine-loading task is naturally represented as a state machine.

For example:

$$
S_0=\text{Idle}
$$

$$
S_1=\text{Wait for Part}
$$

$$
S_2=\text{Pick}
$$

$$
S_3=\text{Wait for Machine}
$$

$$
S_4=\text{Load}
$$

$$
S_5=\text{Return}
$$

Transitions occur only when conditions are satisfied.

This is much more robust than one long sequence with uncontrolled assumptions.

---

# 90–96 min — State Transition Conditions

For example:

$$
S_1\rightarrow S_2
$$

only if:

$$
\text{PartPresent}=1
$$

and:

$$
\text{RobotReady}=1
$$

Similarly:

$$
S_3\rightarrow S_4
$$

only if:

$$
\text{MachineReady}=1
$$

$$
\text{DoorOpen}=1
$$

$$
\text{FixtureReady}=1
$$

This prevents the robot from entering the machine at the wrong time.

---

# 96–102 min — Handshake Signals

Robot and PLC systems communicate using handshake signals.

A simple sequence might be:

Robot outputs:

$$
\text{RobotReady}=1
$$

PLC responds:

$$
\text{MachineReady}=1
$$

Robot commands:

$$
\text{LoadRequest}=1
$$

PLC responds:

$$
\text{LoadPermission}=1
$$

After loading:

$$
\text{LoadComplete}=1
$$

This explicit handshake is much safer than relying only on timing delays.

---

# 102–108 min — Why Fixed Delays Are Weak

Suppose someone programs:

"Wait 3 seconds for the CNC door to open."

What if the door takes 4 seconds because of low pneumatic pressure?

Then the robot may move too early.

Instead, wait for:

$$
\boxed{
\text{DoorOpenSensor}=1
}
$$

with a timeout.

Therefore:

$$
\boxed{
\text{Event-Based Logic}
>
\text{Blind Time-Based Logic}
}
$$

for most machine integration.

---

# 108–114 min — Timeout Logic

Even sensor-based waiting should not continue forever.

Suppose:

$$
T_{\text{wait}}>T_{\max}
$$

Then the controller should generate a fault.

For example:

$$
T_{\max}=10\text{ s}
$$

If machine-ready does not arrive, the robot transitions to:

$$
\boxed{
\text{FAULT: MACHINE RESPONSE TIMEOUT}
}
$$

This prevents indefinite deadlock.

---

# 114–120 min — Deadlock Example

Imagine:

- robot waits for machine-ready;
- machine waits for robot-clear.

Neither signal occurs.

This is a logical deadlock.

A well-designed state machine explicitly defines signal ordering.

For example:

1. robot exits machine;
2. robot sets RobotClear;
3. machine closes door;
4. machine starts cycle.

Clear protocol prevents deadlock.

---

# 120–126 min — Gripper Programming

Gripper control should include verification.

Command:

$$
\text{GripClose}=1
$$

Then wait for:

$$
\text{GripClosed}=1
$$

and perhaps:

$$
\text{PartPresent}=1
$$

If only GripClosed is true but PartPresent is false, the robot may have closed on empty space.

Therefore task success should be checked, not assumed.

---

# 126–132 min — Sensor-Based Branching

Robot programs should react to sensor conditions.

For example:

$$
\text{if PartPresent}=0
$$

then:

$$
\text{RetryPick}
$$

or:

$$
\text{RaiseFault}
$$

Similarly, force sensing can detect failed insertion.

This is where robot programming becomes intelligent rather than purely sequential.

---

# 132–138 min — Search Routine

Suppose the insertion hole location varies slightly.

The robot may perform a search.

For example, a small spiral:

$$
x(t)
=
x_0+r(t)\cos\omega t
$$

$$
y(t)
=
y_0+r(t)\sin\omega t
$$

while maintaining low insertion force.

When insertion is detected, the search stops.

This combines:

- programming;
- force control;
- sensing.

---

# 138–144 min — Vision-Guided Programming

Suppose a camera detects an object pose:

$$
{}^CT_P
$$

We need the object in robot-base coordinates.

If camera calibration gives:

$$
{}^BT_C
$$

then:

$$
\boxed{
{}^BT_P
=
{}^BT_C
{}^CT_P
}
$$

The pickup pose is generated relative to this detected object pose.

This enables flexible handling of parts whose positions vary.

---

# 144–150 min — Vision Latency

Vision introduces delay.

Suppose image corresponds to:

$$
t=t_0
$$

but processing finishes at:

$$
t=t_0+100\text{ ms}
$$

If the conveyor is moving, the part has moved.

If conveyor velocity is:

$$
v_c
$$

then approximate displacement is:

$$
\boxed{
\Delta x=v_cT_d
}
$$

This must be compensated for in high-speed tracking applications.

---

# 150–156 min — Conveyor Tracking

For conveyor tracking:

$$
x_p(t)
=
x_p(t_0)
+
v_c(t-t_0)
$$

if conveyor velocity is approximately constant.

The robot continuously updates the target.

This requires:

- conveyor encoder;
- synchronized timing;
- real-time trajectory adjustment.

It is more demanding than picking a stationary part.

---

# 156–162 min — Online Programming

Online programming means programming directly on the physical robot.

Advantages:

- actual geometry is visible;
- simple for small cells.

Disadvantages:

- production downtime;
- safety risk;
- slow for complex paths.

This approach remains useful for:

- touch-up;
- final calibration;
- simple point teaching.

---

# 162–168 min — Offline Programming

Offline programming creates robot programs in simulation.

The engineer uses:

- CAD model;
- robot model;
- fixture model.

Then trajectories are generated and tested virtually.

Advantages:

- less production downtime;
- easier complex-path generation;
- collision checking before execution.

However, simulation accuracy depends strongly on calibration.

---

# 168–174 min — Why Offline Programs Need Calibration

Suppose virtual robot base differs from actual by:

$$
\Delta x=5\text{ mm}
$$

Then every programmed Cartesian point may be shifted.

So offline programming requires accurate:

$$
{}^WT_B
$$

$$
{}^FT_T
$$

and workpiece frames.

This is why offline programming and calibration are inseparable.

---

# 174–180 min — CAD-Based Programming

For welding or painting, the desired path may come directly from CAD geometry.

For example, a seam curve:

$$
p(s)
$$

is extracted from the CAD model.

Then tool orientation:

$$
R(s)
$$

is assigned based on surface normals.

This can automate programming of complex process paths.

The resulting trajectory still must be checked for:

- reachability;
- collision;
- singularity;
- joint limits.

---

# 180–186 min — Simulation Model Components

A useful robot simulation should include:

1. link geometry;
2. joint limits;
3. kinematics;
4. payload;
5. workcell obstacles;
6. gripper geometry;
7. timing constraints.

A more advanced simulator may also include:

- motor dynamics;
- gearbox compliance;
- sensor noise.

The required fidelity depends on what question the simulation should answer.

---

# 186–192 min — Kinematic Simulation

A kinematic simulation focuses on:

$$
q(t)
$$

and:

$$
T(t)
$$

It is useful for:

- reachability;
- collision checking;
- cycle-time estimation.

It may ignore motor torque and structural flexibility.

This is often sufficient for early layout studies.

---

# 192–198 min — Dynamic Simulation

Dynamic simulation uses:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
}
$$

This allows evaluation of:

- torque;
- acceleration;
- control performance.

It is useful for:

- motor sizing;
- high-speed motion analysis;
- control design.

---

# 198–204 min — Flexible Simulation

For high-performance robots, rigid-body assumptions may be insufficient.

Flexibility may be modeled with:

- spring-damper elements;
- flexible modes;
- finite-element reduction.

For example:

$$
\tau_s
=
K_s(\theta_m/N-q)
+
D_s(\dot\theta_m/N-\dot q)
$$

This captures drivetrain compliance.

Such models are more computationally expensive but important for resonance analysis.

---

# 204–210 min — Collision Simulation

Collision checking should include:

$$
\boxed{
\text{Robot}
+
\text{Tool}
+
\text{Payload}
+
\text{Environment}
}
$$

Collision pairs may include:

- robot against machine;
- tool against fixture;
- robot self-collision.

The simulation should also include safety clearance, not only geometric intersection.

For example:

$$
d_{\min}\ge 50\text{ mm}
$$

may be required in a particular region.

---

# 210–216 min — Near-Miss Analysis

A path that barely avoids collision may not be robust.

Suppose minimum clearance is:

$$
d_{\min}=2\text{ mm}
$$

but calibration uncertainty is:

$$
\pm3\text{ mm}
$$

Then the nominally collision-free path is unsafe in practice.

Therefore simulation should consider uncertainty margins.

This is a powerful systems lesson.

---

# 216–222 min — Cycle-Time Simulation

Suppose the simulated cycle contains multiple segments.

Total cycle time is:

$$
\boxed{
T_{\text{cycle}}
=
\sum_i T_i
}
$$

But realistic simulation should also include:

- gripper delay;
- machine handshake delay;
- sensor confirmation;
- dwell times.

Ignoring these can make simulated production rate unrealistically optimistic.

---

# 222–228 min — Throughput

If one robot cycle takes:

$$
T_c
$$

then ideal cycles per hour are:

$$
\boxed{
N_h
=
\frac{3600}{T_c}
}
$$

If:

$$
T_c=8\text{ s}
$$

then:

$$
N_h=450
$$

cycles/hour theoretically.

Real production throughput will be lower due to:

- machine variation;
- faults;
- loading delays.

---

# 228–234 min — Utilization

Suppose robot is available only a fraction:

$$
U
$$

of time.

Then effective throughput is approximately:

$$
\boxed{
N_{\text{effective}}
=
U
\frac{3600}{T_c}
}
$$

If:

$$
U=0.9
$$

then 450 theoretical cycles/hour becomes:

$$
405
$$

effective cycles/hour.

This connects robot programming to manufacturing-system performance.

---

# 234–240 min — Digital Twin Definition

A digital twin is more than a static CAD model.

A useful digital twin represents the physical robot and can be updated using real system data.

It may contain:

- geometry;
- kinematics;
- dynamics;
- control state;
- calibration;
- operating data.

Conceptually:

$$
\boxed{
\text{Physical Robot}
\leftrightarrow
\text{Digital Model}
}
$$

The information flow may be bidirectional.

---

# 240–246 min — Digital Twin Levels

There are several levels of digital representation.

### Geometry twin

Mostly CAD and collision geometry.

### Kinematic twin

Includes joint motion and frames.

### Dynamic twin

Includes masses, torque, and inertia.

### Operational twin

Includes task state, faults, and production data.

The more detailed the twin, the more kinds of analysis it can support.

---

# 246–252 min — Digital Twin for Commissioning

Before real hardware is ready, the digital twin can be used to test:

- task sequencing;
- PLC logic;
- motion paths;
- collision handling.

This is called virtual commissioning.

Instead of waiting for the physical cell, the engineering team tests software earlier.

This can reduce commissioning time significantly.

---

# 252–258 min — Virtual Commissioning Architecture

A virtual commissioning system may contain:

$$
\boxed{
\text{Real PLC}
}
$$

connected to:

$$
\boxed{
\text{Simulated Robot and Machine}
}
$$

or:

$$
\boxed{
\text{Real Robot Controller}
}
$$

connected to:

$$
\boxed{
\text{Simulated Plant}
}
$$

The control system believes it is operating the actual machine.

This allows realistic logic testing.

---

# 258–264 min — Software-in-the-Loop

Software-in-the-loop means the controller software runs against a simulated robot.

No physical controller hardware is required.

This is useful for:

- algorithm development;
- automated testing;
- debugging.

It is usually the cheapest and fastest simulation stage.

---

# 264–270 min — Hardware-in-the-Loop

Hardware-in-the-loop uses actual control hardware.

For example:

- real robot controller;
- real fieldbus interface;
- simulated motors and mechanism.

This allows testing of:

- timing;
- communication;
- fault behavior.

It is closer to real operation than pure software simulation.

---

# 270–276 min — Real-Time Simulation Requirement

If hardware expects:

$$
1\text{ ms}
$$

control updates, the plant simulator must also run approximately in real time.

If simulation cannot keep up, the controller receives unrealistic timing.

Therefore hardware-in-the-loop simulation needs deterministic computation.

---

# 276–282 min — Digital Twin and Model Updating

Suppose measured motor current is consistently larger than predicted.

The digital twin may update friction estimates.

Or if calibrated robot geometry changes, the twin can update link parameters.

This keeps the digital representation closer to the physical robot.

Thus the twin can evolve over the robot lifecycle.

---

# 282–288 min — Predictive Maintenance with Digital Twin

The twin predicts expected torque:

$$
\tau_{\text{pred}}
$$

The real robot reports:

$$
\tau_{\text{meas}}
$$

Residual:

$$
r_\tau
=
\tau_{\text{meas}}
-
\tau_{\text{pred}}
$$

If residual grows over months, the system may identify abnormal friction or wear.

This is one application of digital-twin-based condition monitoring.

---

# 288–294 min — Program Verification Before Deployment

Before downloading a new program to the robot, verify:

1. syntax;
2. joint limits;
3. Cartesian limits;
4. collision;
5. singularity;
6. speed;
7. payload assumptions;
8. I/O logic.

This creates a pre-deployment gate.

A production robot should not execute arbitrary unverified programs.

---

# 294–300 min — Version Control

Robot programs should be versioned.

For example:

$$
V1.0,\quad V1.1,\quad V2.0
$$

But formal version control is better than manually renaming files.

Record:

- source changes;
- author;
- timestamp;
- reason.

This allows engineers to know exactly which program is running.

---

# 300–306 min — Configuration Versioning

Software is only one part.

Also version:

- TCP values;
- tool masses;
- base frames;
- servo gains;
- safety parameters.

A robot running the correct program with the wrong calibration file can still fail.

Therefore software and configuration should be managed together.

---

# 306–312 min — Deployment Package

A deployment package may include:

- robot program;
- controller configuration;
- calibration data;
- I/O map;
- PLC interface version;
- release notes.

This makes installation reproducible.

Production systems should not depend on undocumented manual edits.

---

# 312–318 min — Rollback

Suppose a new program reduces cycle time but causes occasional insertion failures.

We should be able to return quickly to the previous known-good version.

That is rollback.

So every deployment should preserve:

$$
\boxed{
\text{Previous Stable Configuration}
}
$$

This is standard software engineering applied to robotics.

---

# 318–324 min — Change Control

Any production change should answer:

1. What changed?
2. Why?
3. What risks are introduced?
4. What tests are required?
5. How can we restore the previous version?

This prevents uncontrolled modification of a production robot.

---

# 324–330 min — Simulation Regression Testing

Suppose a robot program is updated.

Do not test only the new feature.

Run a set of previously validated scenarios.

For example:

- normal pickup;
- missing part;
- machine not ready;
- gripper fault;
- emergency stop;
- recovery.

This is regression testing.

It verifies that the new change did not break old functionality.

---

# 330–336 min — Automated Testing

Many robot-software tests can be automated.

For example:

- FK/IK consistency;
- joint-limit verification;
- collision checks;
- state-machine logic;
- timeout behavior.

Automated testing is especially valuable when robot software grows large.

It brings software-engineering discipline into robotics.

---

# 336–342 min — Production Monitoring

After deployment, monitor:

- cycle time;
- fault frequency;
- following error;
- motor temperature;
- communication quality.

A robot may work correctly at commissioning but slowly degrade.

Production monitoring closes the lifecycle loop.

---

# 342–348 min — Key Performance Indicators

Useful KPIs may include:

### Availability

$$
A
$$

### Average cycle time

$$
\bar T_c
$$

### Fault rate

$$
N_{\text{fault}}/\text{day}
$$

### Mean recovery time

### Energy per cycle

### Successful-pick percentage

These convert robot performance into measurable production metrics.

---

# 348–354 min — OEE Concept

In manufacturing, robot-cell performance may contribute to overall equipment effectiveness.

Conceptually:

$$
\boxed{
OEE
=
\text{Availability}
\times
\text{Performance}
\times
\text{Quality}
}
$$

If the robot is fast but frequently faults, availability is poor.

If it runs but frequently misloads parts, quality is poor.

So robot optimization should consider the complete production objective.

---

# 354–360 min — Cycle-Time Optimization Through Programming

A program may be mechanically safe but inefficient.

For example:

- excessive retract distance;
- unnecessary stops;
- long waiting times.

Optimization may include:

- waypoint reduction;
- larger blending radius;
- overlapping I/O actions;
- shorter approach distance.

Simulation makes these changes safer to evaluate.

---

# 360–366 min — Example: Overlapping Gripper Operation

Suppose opening the gripper takes:

$$
0.4\text{ s}
$$

If the robot waits until fully stopped, 0.4 s is added directly to cycle time.

If gripper opening begins during final approach, part of this delay may be hidden.

But timing must be safe.

This is called task overlap.

It is a common method for cycle-time optimization.

---

# 366–372 min — Example: Path Optimization

Suppose original transfer path contains:

$$
P_1,P_2,P_3,P_4,P_5
$$

Collision analysis shows:

$$
P_3
$$

is unnecessary.

Removing it shortens the path.

However, the direct segment must be rechecked for:

- collision;
- singularity;
- speed limits.

Optimization must preserve feasibility.

---

# 372–378 min — Machine Interaction Optimization

Robot cycle time may not be dominated by robot motion.

Suppose robot spends:

$$
2.0\text{ s}
$$

waiting for CNC door operation.

Then reducing robot transfer by 0.1 s gives little benefit.

A better improvement may be coordinating:

- robot approach;
- machine door opening.

System-level optimization is more valuable than optimizing the robot in isolation.

---

# 378–384 min — Error Recovery Programming

A robust robot program needs recovery paths.

Suppose the part is not detected after gripping.

Possible recovery:

1. return to pickup;
2. reopen gripper;
3. retry once;
4. if still unsuccessful, fault.

The recovery logic should be explicit.

Otherwise operators may need to manually reset the cell frequently.

---

# 384–390 min — Recovery Counters

To avoid infinite retry loops, use a counter.

For example:

$$
N_{\text{retry}}\le2
$$

If retries exceed the limit:

$$
\boxed{
\text{Raise Fault}
}
$$

This makes task behavior predictable.

---

# 390–396 min — Restart After Interruption

Suppose power or production is interrupted while the robot holds a part.

The system must determine:

- does robot still hold the part?
- where is the robot?
- is the machine safe?
- what state should restart from?

A robust system should not simply restart from program line 1.

It requires state-aware recovery.

---

# 396–402 min — Persistent State

Some important information may need to survive restart:

- whether payload is held;
- current production step;
- tool selection.

However, persisted state must be validated against physical sensors after reboot.

Software memory should not override physical reality.

If the database says:

$$
\text{PartHeld}=1
$$

but sensor says:

$$
\text{PartPresent}=0
$$

the discrepancy must be resolved safely.

---

# 402–408 min — Human-Machine Interface

The operator interface should show:

- robot state;
- current task;
- fault message;
- production count;
- recovery instructions.

A good interface reduces operator error.

For example, instead of:

"FAULT 0x32A7"

display:

"Part not detected after gripper closure. Check pickup station or press Retry."

Human factors matter in industrial robotics.

---

# 408–414 min — Manual Mode

Manual mode should allow controlled functions such as:

- jog joint;
- jog Cartesian;
- open/close gripper;
- move to service position.

Manual mode should have appropriate safety restrictions.

It should not simply bypass all automated safety logic.

---

# 414–420 min — Coordinate Jogging

Manual jogging can occur in:

- joint coordinates;
- base coordinates;
- tool coordinates.

For tool-frame jogging, a command such as:

$$
\Delta z_T=10\text{ mm}
$$

means move 10 mm along the tool's local z-axis.

The controller transforms this into base coordinates and then joint motion.

This is a practical application of frame transformations.

---

# 420–426 min — Teach Points and Named Poses

Rather than storing anonymous numerical arrays, use meaningful names:

- Home;
- PickApproach;
- Pick;
- MachineApproach;
- Insert;
- SafeRetreat.

This makes programs easier to understand and maintain.

Programming quality affects maintenance quality.

---

# 426–432 min — Program Comments and Documentation

Important motion points should document:

- purpose;
- coordinate frame;
- expected payload;
- process assumptions.

For example:

"InsertPose — TCP in MachineFrame; valid only with GripperA."

This prevents future engineers from misusing the point.

---

# 432–438 min — Digital Twin for Operator Training

The digital twin can also train operators.

They can practice:

- startup;
- fault recovery;
- program selection.

without risking actual equipment.

This reduces commissioning burden and improves readiness before production launch.

---

# 438–444 min — Digital Twin Limitations

A digital twin is not automatically accurate.

Potential mismatches include:

- wrong friction;
- imperfect collision geometry;
- calibration differences;
- unknown delays.

Therefore:

$$
\boxed{
\text{Simulation Success}
\neq
\text{Guaranteed Physical Success}
}
$$

Real commissioning remains necessary.

---

# 444–450 min — Model Validation Loop

A good process is:

$$
\boxed{
\text{Simulate}
\rightarrow
\text{Measure}
\rightarrow
\text{Compare}
\rightarrow
\text{Update Model}
}
$$

For example:

Predicted cycle time:

$$
8.0\text{ s}
$$

Measured:

$$
8.7\text{ s}
$$

Find the difference.

Perhaps real gripper delay is longer.

Update the simulation.

The twin becomes more accurate over time.

---

# 450–456 min — Production Deployment Procedure

A controlled deployment may be:

1. approve software revision;
2. simulate;
3. run automated tests;
4. back up current robot configuration;
5. install new version;
6. test in manual/slow mode;
7. test automatic mode without product;
8. test with product;
9. monitor initial production cycles;
10. formally release.

This reduces deployment risk.

---

# 456–462 min — Pilot Production

Before full-rate production, run a limited pilot.

Measure:

- cycle time;
- fault rate;
- part quality;
- operator issues.

This often reveals problems not visible during engineering tests.

Pilot production is an important bridge between commissioning and normal operation.

---

# 462–468 min — Production Ramp-Up

Increase production gradually.

For example:

- 25% speed;
- 50%;
- 75%;
- 100%.

At each level verify:

- temperature;
- tracking;
- vibration;
- process quality.

This is especially useful for new high-speed applications.

---

# 468–474 min — Continuous Improvement

After deployment, improvement continues.

Suppose data show:

- 30% of faults are failed picks;
- 20% are machine timeouts;
- 10% are insertion faults.

Then focus engineering effort on the largest contributors.

This is data-driven improvement.

The robot itself becomes a source of engineering information.

---

# 474–480 min — Pareto Analysis

Faults can be sorted by frequency.

Suppose:

| Fault | Count |
|---|---:|
| Failed pick | 120 |
| Machine timeout | 70 |
| Insertion fault | 30 |
| Network fault | 10 |

A Pareto approach focuses first on failed picks.

This often gives more production improvement than optimizing rare technical faults.

---

# 480–486 min — Root-Cause Feedback to Design

If failed picks are caused by part-position variation, possible solutions include:

- better conveyor fixturing;
- vision guidance;
- compliant gripper.

The answer may not be "improve the robot controller."

Production data should feed back into mechanical and system design.

---

# 486–492 min — Complete Deployment Architecture

A production robotic cell can be represented as:

$$
\boxed{
\text{MES / Production System}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{PLC / Cell Controller}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Robot Controller}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Servo Drives}
}
$$

$$
\downarrow
$$

$$
\boxed{
\text{Physical Robot}
}
$$

Parallel systems include:

- safety controller;
- vision;
- diagnostics;
- digital twin.

This is the larger industrial context of robot deployment.

---

# 492–498 min — Cyber-Physical Perspective

A modern robot cell is a cyber-physical system.

The physical side includes:

- motors;
- mechanisms;
- sensors.

The cyber side includes:

- algorithms;
- communication;
- databases;
- digital twins.

The two interact continuously.

Therefore modern robot engineers need both:

- physical engineering;
- software-system thinking.

---

# 498–504 min — Main Programming Mistakes

Let us review common mistakes.

### Mistake 1

Using fixed time delays instead of sensor handshakes.

### Mistake 2

No timeout on waiting conditions.

### Mistake 3

No recovery logic.

### Mistake 4

Hard-coding all speeds and positions.

### Mistake 5

Ignoring coordinate frames in program data.

### Mistake 6

Using exact stops at every point and then wondering why cycle time is poor.

---

# 504–510 min — Main Simulation Mistakes

### Mistake 7

Assuming nominal CAD geometry equals the real cell.

### Mistake 8

Not including the carried workpiece in collision checks.

### Mistake 9

Ignoring gripper and machine delays when estimating cycle time.

### Mistake 10

Assuming simulation means real commissioning is unnecessary.

### Mistake 11

Failing to update the digital twin after real measurements become available.

---

# 510–516 min — Main Deployment Mistakes

### Mistake 12

Updating production software without backup.

### Mistake 13

Changing configuration without recording it.

### Mistake 14

Deploying directly at full production speed.

### Mistake 15

No regression testing.

### Mistake 16

No rollback plan.

These are systems-engineering failures, not robotics-theory failures, but they can cause serious production problems.

---

# 516–522 min — Programming Quality as Engineering Quality

A well-programmed robot should be:

- deterministic;
- readable;
- modular;
- recoverable;
- testable.

A short program is not necessarily a good program.

A good program makes normal operation and abnormal recovery equally clear.

This is especially important in industrial environments where many engineers and technicians may maintain the system over years.

---

# 522–528 min — Full Lifecycle Loop

The final robot lifecycle is:

$$
\boxed{
\text{Design}
}
$$

$$
\rightarrow
\boxed{
\text{Simulate}
}
$$

$$
\rightarrow
\boxed{
\text{Program}
}
$$

$$
\rightarrow
\boxed{
\text{Virtual Commission}
}
$$

$$
\rightarrow
\boxed{
\text{Physical Commission}
}
$$

$$
\rightarrow
\boxed{
\text{Deploy}
}
$$

$$
\rightarrow
\boxed{
\text{Monitor}
}
$$

$$
\rightarrow
\boxed{
\text{Improve}
}
$$

Then the cycle continues.

---

# 528–534 min — Connection to the Entire Course

Let us connect today's topic to everything we studied.

Robot programming uses:

$$
\boxed{
\text{Kinematics}
}
$$

for motion commands.

Simulation uses:

$$
\boxed{
\text{Dynamics}
}
$$

for torque prediction.

Path generation uses:

$$
\boxed{
\text{Planning}
}
$$

Trajectory execution uses:

$$
\boxed{
\text{Control}
}
$$

Deployment uses:

$$
\boxed{
\text{Implementation}
}
$$

So industrial programming is not separate from robotics theory.

It is where the theory becomes operational.

---

# 534–540 min — Final Summary

Let us summarize the main ideas.

Joint-space programming specifies:

$$
q_d
$$

Cartesian programming specifies:

$$
T_d
$$

Linear motion uses:

$$
\boxed{
p(s)=p_0+s(p_f-p_0)
}
$$

A task state machine coordinates robot behavior.

Handshakes should be event-based rather than relying only on fixed delays.

Offline programming requires accurate calibration.

Simulation should verify:

- reachability;
- collision;
- singularity;
- cycle time.

A digital twin links physical and simulated systems.

Virtual commissioning allows control logic to be tested before full physical deployment.

Production deployment should include:

- backup;
- simulation;
- testing;
- staged rollout;
- rollback capability.

The most important idea is:

$$
\boxed{
\text{A production robot must be programmable, verifiable, recoverable, and maintainable—not merely controllable.}
}
$$

---

# 540–548 min — Review Questions

Please review the following questions:

1. What is robot programming?
2. What are the different levels of robot programming?
3. What is the difference between joint and Cartesian motion?
4. When is linear interpolation necessary?
5. What is circular interpolation used for?
6. Why are acceleration and jerk important even if the program specifies only speed?
7. What is the difference between exact-stop and blended motion?
8. How does blending affect cycle time?
9. Why should robot programs be modular?
10. Why should speeds and timeouts be parameters?
11. What is a task state machine?
12. Why are handshake signals important?
13. Why are fixed waiting times less reliable than sensor-based conditions?
14. What is a timeout?
15. What is a logical deadlock?
16. Why should grip success be verified?
17. How can a search routine help with uncertain insertion?
18. How is a vision-detected pose transformed into robot coordinates?
19. Why does camera latency matter?
20. What is conveyor tracking?
21. What is the difference between online and offline programming?
22. Why does offline programming depend strongly on calibration?
23. How can CAD geometry be used to generate robot paths?
24. What is the difference between kinematic and dynamic simulation?
25. Why might flexible-joint simulation be necessary?
26. Why should collision checking include the payload?
27. Why is clearance important in addition to simple collision detection?
28. How is robot cycle time calculated?
29. How is theoretical throughput derived from cycle time?
30. What is a digital twin?
31. What are different levels of digital-twin fidelity?
32. What is virtual commissioning?
33. What is software-in-the-loop?
34. What is hardware-in-the-loop?
35. Why must hardware-in-the-loop simulation run in real time?
36. How can a digital twin support predictive maintenance?
37. Why should robot programs be version controlled?
38. Why should calibration files be versioned as well?
39. What is rollback?
40. What is regression testing?
41. Why is pilot production useful?
42. What is OEE conceptually?
43. How can task overlap reduce cycle time?
44. Why can optimizing robot motion alone fail to improve cell throughput?
45. Why is state-aware recovery important after an interruption?
46. Why should stored software state be verified against physical sensors?
47. How can operator-interface quality affect robot safety and productivity?
48. Why should a digital twin be updated using real measurements?
49. Why should production deployment proceed gradually?
50. What is the purpose of continuous improvement after commissioning?

The next section is **6-7. Final Course Review and Integrated Robot Design Methodology**, where we can consolidate the entire course into one systematic engineering methodology, derive the main equations chapter by chapter, connect them into a single design workflow, and prepare a comprehensive final-exam-style review.

## Prompt:
9/26/2026, 6:33:26 AM

next question, in more detail.

## Response:
9/26/2026, 6:33:28 AM

# Section 6-7. Final Course Review and Integrated Robot Design Methodology

## Lecture duration: approximately 70 minutes

Good morning, everyone.

Today we arrive at the final integrated section of the course.

Over the previous chapters, we studied robotics as a sequence of individual technical subjects:

$$
\text{Mechanism}
$$

$$
\text{Kinematics}
$$

$$
\text{Dynamics}
$$

$$
\text{Planning}
$$

$$
\text{Control}
$$

$$
\text{Implementation}
$$

But a real robot does not separate these subjects.

A real robot integrates all of them simultaneously.

Therefore, today's goal is to reconstruct the entire course as one complete engineering methodology.

The central question is:

> If you were asked tomorrow to design a new robot from the beginning, what sequence of reasoning, modeling, calculation, simulation, control design, calibration, and validation would you follow?

Today, we will answer that systematically.

The final integrated chain is:

$$
\boxed{
\text{Application Requirement}
\rightarrow
\text{Robot Architecture}
\rightarrow
\text{Mechanism}
\rightarrow
\text{Kinematics}
\rightarrow
\text{Dynamics}
\rightarrow
\text{Planning}
\rightarrow
\text{Control}
\rightarrow
\text{Implementation}
\rightarrow
\text{Calibration}
\rightarrow
\text{Validation}
}
$$

---

# 0–8 min — The First Principle: Start From the Task

The first mistake in robot design is often starting with the robot itself.

Someone asks:

"What motor should I use?"

That is too early.

Before selecting a motor, we need to understand the task.

Suppose the application is:

- payload $m_p$;
- required reach $R$;
- required tool orientation;
- cycle time $T_c$;
- positioning accuracy;
- interaction force;
- environment constraints.

Then we can convert those into engineering requirements.

For example:

$$
\boxed{
\text{Payload}
\rightarrow
\text{Joint Torque}
}
$$

$$
\boxed{
\text{Reach}
\rightarrow
\text{Link Length}
}
$$

$$
\boxed{
\text{Accuracy}
\rightarrow
\text{Stiffness + Encoder + Calibration}
}
$$

$$
\boxed{
\text{Cycle Time}
\rightarrow
\text{Velocity + Acceleration + Torque}
}
$$

This is the beginning of robot systems engineering.

---

# 8–16 min — Requirement Decomposition

Let us divide robot requirements into categories.

## Functional requirements

What must the robot do?

Examples:

- pick;
- place;
- weld;
- assemble;
- inspect.

## Geometric requirements

What workspace is required?

Examples:

$$
x_{\min},x_{\max}
$$

$$
y_{\min},y_{\max}
$$

$$
z_{\min},z_{\max}
$$

## Dynamic requirements

How fast must it move?

$$
\dot q_{\max},\quad \ddot q_{\max}
$$

## Load requirements

$$
m_p,\quad F,\quad M
$$

## Accuracy requirements

$$
e_{\text{position}}
$$

$$
e_{\text{orientation}}
$$

## Interaction requirements

$$
F_d
$$

if contact is involved.

## Safety requirements

What hazards must be controlled?

This decomposition should happen before detailed design.

---

# 16–24 min — Selecting the Robot Architecture

Now choose the robot mechanism.

Possible architectures include:

- Cartesian;
- SCARA;
- articulated serial;
- parallel;
- mobile manipulator.

The choice should follow the task.

For example:

### Cartesian robot

Advantages:

- simple kinematics;
- high stiffness.

### SCARA

Advantages:

- fast planar assembly;
- simple vertical insertion.

### Six-axis articulated robot

Advantages:

- orientation flexibility;
- large dexterous workspace.

### Parallel robot

Advantages:

- high stiffness;
- high dynamic performance.

No architecture is universally best.

---

# 24–32 min — Degrees of Freedom

The number of independent generalized coordinates is:

$$
q=
\begin{bmatrix}
q_1\\
q_2\\
\vdots\\
q_n
\end{bmatrix}
$$

For general rigid-body positioning in 3D:

$$
\boxed{
6\text{ DOF}
}
$$

are normally required.

If:

$$
n>6
$$

the robot is kinematically redundant.

Redundancy can be useful for:

- obstacle avoidance;
- joint-limit avoidance;
- singularity avoidance.

So DOF selection affects not only workspace but also planning and control.

---

# 32–40 min — Mobility Review

Recall the spatial mobility expression:

$$
\boxed{
M
=
6(N-1-J)
+
\sum_{i=1}^{J}f_i
}
$$

for an idealized mechanism.

For planar mechanisms:

$$
\boxed{
M
=
3(N-1-J)
+
\sum f_i
}
$$

These formulas help us verify whether the mechanism has the intended number of independent motions.

However, practical robot design also needs to consider:

- passive constraints;
- singularities;
- structural deformation.

Mobility alone does not guarantee useful workspace.

---

# 40–48 min — Joint Selection

The most common joints are:

### Revolute

$$
q_i=\theta_i
$$

### Prismatic

$$
q_i=d_i
$$

Revolute joints are common in articulated arms.

Prismatic joints are common in Cartesian robots.

The joint arrangement determines:

- workspace;
- singularities;
- mechanical complexity.

So mechanism design immediately influences later kinematic and control behavior.

---

# 48–56 min — Mechanical Components

Each joint includes more than an actuator.

A practical joint may contain:

$$
\boxed{
\text{Motor}
+
\text{Reducer}
+
\text{Bearing}
+
\text{Encoder}
+
\text{Brake}
+
\text{Housing}
}
$$

The designer must balance:

- torque;
- stiffness;
- backlash;
- mass;
- inertia;
- thermal performance.

This reminds us that robotics is fundamentally mechatronic.

---

# 56–64 min — Position and Orientation Representation

Once the mechanism is selected, we need mathematical representation.

Position is:

$$
p=
\begin{bmatrix}
x\\y\\z
\end{bmatrix}
$$

Orientation is represented by a rotation matrix:

$$
R\in SO(3)
$$

with:

$$
\boxed{
R^TR=I
}
$$

and:

$$
\boxed{
\det R=1
}
$$

This gives us the basic mathematical language of robot geometry.

---

# 64–72 min — Homogeneous Transformation Review

Position and orientation are combined into:

$$
\boxed{
T
=
\begin{bmatrix}
R&p\\
0&1
\end{bmatrix}
}
$$

Coordinate composition is:

$$
\boxed{
{}^AT_C
=
{}^AT_B
{}^BT_C
}
$$

The inverse is:

$$
\boxed{
T^{-1}
=
\begin{bmatrix}
R^T&-R^Tp\\
0&1
\end{bmatrix}
}
$$

This equation appears everywhere in robotics.

It is used in:

- forward kinematics;
- calibration;
- vision;
- tool transformations.

---

# 72–80 min — Forward Kinematics

Forward kinematics asks:

> If I know all joint coordinates, where is the tool?

Mathematically:

$$
\boxed{
x=f(q)
}
$$

or:

$$
\boxed{
{}^0T_n=T(q_1,\ldots,q_n)
}
$$

For serial robots:

$$
{}^0T_n
=
{}^0T_1
{}^1T_2
\cdots
{}^{n-1}T_n
$$

This is one of the most fundamental computations in the robot controller.

---

# 80–88 min — DH Review

The standard DH transformation is:

$$
\boxed{
{}^{i-1}T_i
=
R_z(\theta_i)
T_z(d_i)
T_x(a_i)
R_x(\alpha_i)
}
$$

The four parameters are:

$$
\theta_i,\quad
d_i,\quad
a_i,\quad
\alpha_i
$$

The important implementation lesson is:

> A consistent coordinate convention matters more than memorizing one notation.

Mixing DH conventions is a common source of software errors.

---

# 88–96 min — Inverse Kinematics Review

Inverse kinematics asks:

> What joint configuration produces the desired tool pose?

$$
\boxed{
q=f^{-1}(x_d)
}
$$

Unlike forward kinematics, IK may have:

- zero solutions;
- one solution;
- multiple solutions;
- infinitely many solutions.

Therefore IK is not just an equation solver.

It is also a decision problem.

The controller must choose a useful solution.

---

# 96–104 min — 2R IK Example

For a planar two-link arm:

$$
x=L_1\cos\theta_1+L_2\cos(\theta_1+\theta_2)
$$

$$
y=L_1\sin\theta_1+L_2\sin(\theta_1+\theta_2)
$$

Define:

$$
D
=
\frac{x^2+y^2-L_1^2-L_2^2}
{2L_1L_2}
$$

Then:

$$
\boxed{
\theta_2
=
\operatorname{atan2}
\left(
\pm\sqrt{1-D^2},
D
\right)
}
$$

The two signs correspond to elbow-up and elbow-down solutions.

This simple example captures the general idea of IK multiplicity.

---

# 104–112 min — Reachability

For the 2R arm:

$$
\boxed{
|L_1-L_2|
\le
r
\le
L_1+L_2
}
$$

where:

$$
r=\sqrt{x^2+y^2}
$$

If the target lies outside this region, no real IK solution exists.

For a six-axis robot, reachability is more complex but the principle is the same.

A planner should reject unreachable goals before trajectory generation.

---

# 112–120 min — Velocity Kinematics

Differentiate forward kinematics:

$$
\boxed{
\dot x
=
J(q)\dot q
}
$$

The Jacobian is one of the most important matrices in robotics.

It connects:

- joint velocity;
- Cartesian velocity;
- force;
- singularity analysis.

The transpose relationship is:

$$
\boxed{
\tau
=
J^TF
}
$$

So one matrix connects both motion and force.

---

# 120–128 min — Jacobian Construction

For a revolute joint:

$$
\boxed{
J_i
=
\begin{bmatrix}
z_{i-1}\times(o_n-o_{i-1})\\
z_{i-1}
\end{bmatrix}
}
$$

For a prismatic joint:

$$
\boxed{
J_i
=
\begin{bmatrix}
z_{i-1}\\
0
\end{bmatrix}
}
$$

This geometric construction is extremely useful for serial manipulators.

---

# 128–136 min — Singularities

A singular configuration occurs when:

$$
\boxed{
\operatorname{rank}(J)
}
$$

decreases.

For square $J$:

$$
\det J=0
$$

A singularity may cause:

- loss of Cartesian mobility;
- very large joint velocities;
- poor control conditioning.

Therefore singularities should be considered in:

- mechanism design;
- planning;
- control.

---

# 136–144 min — Singular-Value Interpretation

Using:

$$
J=U\Sigma V^T
$$

the singular values are:

$$
\sigma_1,\ldots,\sigma_m
$$

The smallest singular value:

$$
\sigma_{\min}
$$

approaching zero indicates proximity to singularity.

The condition number is:

$$
\boxed{
\kappa(J)
=
\frac{\sigma_{\max}}
{\sigma_{\min}}
}
$$

This gives a more informative measure than checking a determinant alone.

---

# 144–152 min — Manipulability

One common measure is:

$$
\boxed{
w(q)
=
\sqrt{\det(JJ^T)}
}
$$

Low $w$ indicates poor local dexterity.

This can be used in planning.

For example:

$$
J_{\text{plan}}
=
J_{\text{length}}
+
\lambda
\frac{1}{w+\varepsilon}
$$

This encourages paths away from singularities.

---

# 152–160 min — Dynamics Review

Now we move from geometry to forces and torques.

The standard manipulator equation is:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
+
\tau_f
=
\tau
}
$$

This equation is one of the central equations of robotics.

Each term has physical meaning.

---

# 160–168 min — Inertia Matrix

$$
M(q)
$$

represents configuration-dependent inertia.

Important properties include:

$$
\boxed{
M(q)=M^T(q)
}
$$

and:

$$
\boxed{
M(q)>0
}
$$

for physical configurations.

This means kinetic energy can be written as:

$$
\boxed{
K
=
\frac12
\dot q^TM(q)\dot q
}
$$

---

# 168–176 min — Coriolis and Centrifugal Terms

The term:

$$
C(q,\dot q)\dot q
$$

contains velocity-dependent coupling.

These effects become more significant at higher speed.

This is why a robot that behaves well slowly may show larger tracking error when moving fast.

Independent joint control treats much of this coupling as disturbance.

Inverse dynamics compensates it explicitly.

---

# 176–184 min — Gravity

Gravity torque is:

$$
g(q)
$$

For a horizontal-axis joint, it may vary strongly with configuration.

At static equilibrium:

$$
\dot q=0,\quad \ddot q=0
$$

so:

$$
\boxed{
\tau=g(q)
}
$$

This makes gravity compensation one of the easiest model-based improvements to practical robot control.

---

# 184–192 min — Newton–Euler vs Lagrangian

We studied two major methods.

## Newton–Euler

Uses force and moment recursion.

Good for efficient computation.

## Lagrangian

Uses energy:

$$
L=K-P
$$

with:

$$
\boxed{
\frac{d}{dt}
\left(
\frac{\partial L}{\partial\dot q_i}
\right)
-
\frac{\partial L}{\partial q_i}
=
\tau_i
}
$$

Good for analytical understanding and derivation.

Both produce the same physical dynamics when implemented consistently.

---

# 192–200 min — Actuator Sizing

Once dynamics are known, calculate required torque:

$$
\tau(t)
$$

Motor sizing should consider both:

$$
\boxed{
\tau_{\text{peak}}
}
$$

and:

$$
\boxed{
\tau_{\text{RMS}}
=
\sqrt{
\frac1T
\int_0^T\tau^2(t)dt
}
}
$$

Peak torque determines short-term capability.

RMS torque relates strongly to thermal loading.

Both are necessary.

---

# 200–208 min — Gear Ratio Review

If:

$$
N=\frac{\omega_m}{\omega_j}
$$

then:

$$
\boxed{
\omega_m=N\omega_j
}
$$

and ideally:

$$
\boxed{
\tau_j
\approx
\eta N\tau_m
}
$$

Load inertia reflected to the motor is:

$$
\boxed{
J_{L,m}
=
\frac{J_L}{N^2}
}
$$

This explains why reducers are so important in industrial robot joints.

---

# 208–216 min — Planning Review

Path planning asks:

> How do we move from start to goal without collision?

We define configuration space:

$$
\mathcal C
$$

Obstacle configurations:

$$
\mathcal C_{\text{obs}}
$$

Free space:

$$
\boxed{
\mathcal C_{\text{free}}
=
\mathcal C
\setminus
\mathcal C_{\text{obs}}
}
$$

A valid path satisfies:

$$
q(s)\in\mathcal C_{\text{free}}
$$

for all:

$$
0\le s\le1
$$

---

# 216–224 min — Path vs Trajectory

This distinction should now be automatic.

Path:

$$
\boxed{
q=q(s)
}
$$

Trajectory:

$$
\boxed{
q=q(t)
}
$$

The path tells us where to go.

The trajectory tells us when to be there.

This separation is fundamental for robot planning.

---

# 224–232 min — Classical Planning Algorithms

We studied several families.

### Graph search

- Dijkstra;
- A*.

### Potential field

Uses:

$$
U(q)
$$

and:

$$
F=-\nabla U
$$

### Sampling-based

- PRM;
- RRT;
- RRT*.

No single planner is best for every problem.

Selection depends on:

- dimension;
- obstacle complexity;
- optimality requirement;
- real-time requirements.

---

# 232–240 min — Trajectory Planning Review

For a cubic polynomial:

$$
q(t)
=
a_0+a_1t+a_2t^2+a_3t^3
$$

With zero endpoint velocities:

$$
\boxed{
q(t)
=
q_0
+
3\frac{\Delta q}{T^2}t^2
-
2\frac{\Delta q}{T^3}t^3
}
$$

For smoother endpoint acceleration, quintic trajectories are useful.

---

# 240–248 min — Quintic Review

Normalized time:

$$
s=\frac{t}{T}
$$

A common quintic profile is:

$$
\boxed{
q(s)
=
q_0
+
\Delta q
(10s^3-15s^4+6s^5)
}
$$

This gives zero:

- initial velocity;
- final velocity;
- initial acceleration;
- final acceleration.

It is very useful for smooth robot motion.

---

# 248–256 min — Trapezoidal and S-Curve Profiles

Trapezoidal velocity profiles contain:

1. acceleration;
2. constant velocity;
3. deceleration.

S-curves additionally limit:

$$
j=\dddot q
$$

This reduces mechanical shock.

For heavy payloads and high-speed robots, jerk limiting can significantly improve motion quality.

---

# 256–264 min — Joint Synchronization

Each joint may require a different minimum motion time:

$$
T_i
$$

For synchronized motion:

$$
\boxed{
T=\max_i T_i
}
$$

Then faster joints are slowed so all joints finish simultaneously.

This is a simple but fundamental idea in multi-axis control.

---

# 264–272 min — Control Review: Feedback

The central control variable is tracking error:

$$
\boxed{
e=q_d-q
}
$$

Simple PD control:

$$
\boxed{
\tau
=
K_pe
+
K_d\dot e
}
$$

This creates virtual stiffness and damping.

For a simplified joint:

$$
J\ddot e
+
(B+K_d)\dot e
+
K_pe
=
0
$$

---

# 272–280 min — PID Review

PID control adds integral action:

$$
\boxed{
\tau
=
K_pe
+
K_d\dot e
+
K_i\int e\,dt
}
$$

Integral action is useful for eliminating persistent static error.

But it may cause:

- windup;
- overshoot.

Therefore actuator saturation and anti-windup should be considered.

---

# 280–288 min — Independent Joint Control

Independent joint control treats each joint approximately as a separate servo axis.

Advantages:

- simple;
- modular;
- easy to tune.

Limitations:

- dynamic coupling is not explicitly compensated.

This approach remains extremely important in real industrial robots.

---

# 288–296 min — Inverse Dynamics Review

Computed-torque control uses:

$$
\boxed{
\tau
=
M(q)v
+
C(q,\dot q)\dot q
+
g(q)
}
$$

with:

$$
\boxed{
v
=
\ddot q_d
+
K_d\dot e
+
K_pe
}
$$

Ideally:

$$
\boxed{
\ddot e
+
K_d\dot e
+
K_pe
=
0
}
$$

This is nonlinear feedback linearization.

---

# 296–304 min — Robust Control Review

When the model is uncertain, robust control adds disturbance tolerance.

A sliding variable is:

$$
\boxed{
s
=
\dot e+\Lambda e
}
$$

A robust term may use:

$$
\boxed{
u_r
=
-K\operatorname{sgn}(s)
}
$$

or a smoothed version:

$$
\operatorname{sat}\left(\frac{s}{\phi}\right)
$$

The main challenge is balancing robustness and chattering.

---

# 304–312 min — Adaptive Control Review

Robot dynamics can often be written:

$$
\boxed{
\tau
=
Y(q,\dot q,\ddot q)\theta
}
$$

Adaptive control estimates:

$$
\hat\theta(t)
$$

online.

A representative adaptation law is:

$$
\boxed{
\dot{\hat\theta}
=
\Gamma Y^Ts
}
$$

The important conceptual distinction is:

$$
\boxed{
\text{Tracking convergence}
\neq
\text{Parameter convergence}
}
$$

Parameter convergence generally requires persistent excitation.

---

# 312–320 min — Force Control Review

When the robot contacts the environment:

$$
\boxed{
\tau
=
J^TF
}
$$

becomes central.

A contact model may be:

$$
\boxed{
F_e
=
K_e(x-x_e)
+
B_e\dot x
}
$$

Pure position control can generate excessive force against a stiff environment.

So interaction control becomes necessary.

---

# 320–328 min — Impedance Review

Desired interaction behavior:

$$
\boxed{
M_d\ddot e
+
D_d\dot e
+
K_de
=
F_{\text{ext}}
}
$$

This makes the robot behave like a virtual mechanical system.

Impedance control is valuable for:

- assembly;
- polishing;
- human interaction.

It controls the relationship between force and motion rather than only one variable.

---

# 328–336 min — Implementation Review

The real robot control chain is:

$$
\boxed{
\text{Trajectory}
\rightarrow
\text{Controller}
\rightarrow
\text{Servo Drive}
\rightarrow
\text{Motor}
\rightarrow
\text{Reducer}
\rightarrow
\text{Joint}
}
$$

Feedback is:

$$
\boxed{
\text{Encoder}
\rightarrow
\text{Controller}
}
$$

This loop executes periodically at:

$$
t_k=kT_s
$$

---

# 336–344 min — Real-Time Software Review

A real-time cycle may be:

1. read feedback;
2. estimate state;
3. interpolate trajectory;
4. compute control;
5. apply limits;
6. send commands.

The critical principle is:

$$
\boxed{
\text{Predictable timing}
>
\text{High average speed}
}
$$

for hard real-time servo control.

---

# 344–352 min — Sensor and Network Integration

A robot may use:

- encoders;
- force sensors;
- vision;
- I/O.

Data must be:

- synchronized;
- timestamped;
- transformed into correct coordinate frames.

Industrial networks may connect multiple drives.

The key issue is not simply communication speed but deterministic timing.

---

# 352–360 min — Calibration Review

Important calibrations include:

### Joint-zero calibration

$$
q_i=q_{m,i}-\delta_i
$$

### Tool calibration

$$
{}^BT_T
=
{}^BT_F{}^FT_T
$$

### Base/workpiece calibration

$$
{}^BT_T
=
{}^BT_U{}^UT_T
$$

### Camera calibration

for vision-guided operation.

Without calibration, mathematically correct motion still produces inaccurate physical behavior.

---

# 360–368 min — Accuracy vs Repeatability

Remember:

### Accuracy

How close the robot is to the commanded absolute position.

### Repeatability

How consistently it returns to the same position.

A robot may have:

- excellent repeatability;
- poor absolute accuracy.

Calibration improves systematic accuracy.

Mechanical randomness limits repeatability.

---

# 368–376 min — Safety Review

Robot safety should use layers.

Possible layers include:

- mechanical design;
- guards;
- interlocks;
- safe motion monitoring;
- emergency stop;
- brakes.

Safety should not rely solely on ordinary application software.

The central principle is:

$$
\boxed{
\text{Safety is a system property.}
}
$$

---

# 376–384 min — Diagnostics Review

Useful health signals include:

Tracking error:

$$
e_f=q_d-q
$$

Torque residual:

$$
r_\tau
=
\tau_{\text{meas}}
-
\tau_{\text{model}}
$$

Vibration RMS:

$$
a_{\text{RMS}}
=
\sqrt{\frac1T\int_0^Ta^2dt}
$$

Temperature:

$$
T(t)
$$

These can support:

- fault detection;
- maintenance;
- predictive diagnostics.

---

# 384–392 min — Reliability Review

For a simple constant failure-rate model:

$$
\boxed{
R(t)=e^{-\lambda t}
}
$$

and:

$$
\boxed{
\text{MTBF}=\frac1\lambda
}
$$

Availability:

$$
\boxed{
A
=
\frac{\text{MTBF}}
{\text{MTBF}+\text{MTTR}}
}
$$

This teaches an important lesson:

A robot should not only fail rarely.

It should also be repairable quickly.

---

# 392–400 min — Maintenance Review

We distinguished:

### Corrective maintenance

Repair after failure.

### Preventive maintenance

Service on a schedule.

### Predictive maintenance

Service based on condition.

A mature robot system uses all three.

The best strategy depends on:

- criticality;
- fault detectability;
- downtime cost.

---

# 400–408 min — Simulation and Digital Twin Review

Simulation can be:

- kinematic;
- dynamic;
- flexible.

A digital twin extends simulation by staying connected conceptually or operationally with the physical robot.

It can support:

- virtual commissioning;
- cycle-time analysis;
- predictive maintenance.

But:

$$
\boxed{
\text{Simulation success does not eliminate physical validation.}
}
$$

---

# 408–416 min — Full Integrated Design Workflow

Let us now define a complete methodology.

## Step 1

Define task and requirements.

## Step 2

Select robot architecture.

## Step 3

Choose link dimensions and joint types.

## Step 4

Build kinematic model.

## Step 5

Analyze workspace and singularities.

## Step 6

Build dynamic model.

## Step 7

Size motors, reducers, brakes.

## Step 8

Design sensors and electronics.

## Step 9

Plan paths and trajectories.

## Step 10

Design controller.

## Step 11

Implement real-time software.

## Step 12

Calibrate.

## Step 13

Commission.

## Step 14

Validate.

## Step 15

Monitor and maintain.

This is the full robot-engineering lifecycle.

---

# 416–424 min — Design Iteration

The workflow is not strictly one-way.

Suppose dynamic analysis shows:

$$
\tau_{\max}
$$

is too large.

Possible responses:

- larger motor;
- higher gear ratio;
- lighter link;
- shorter link;
- slower trajectory.

Therefore we return to earlier design stages.

This creates an iterative loop:

$$
\boxed{
\text{Model}
\rightarrow
\text{Evaluate}
\rightarrow
\text{Modify}
\rightarrow
\text{Model Again}
}
$$

That is how real engineering progresses.

---

# 424–432 min — Optimization View

The entire robot-design problem can be written conceptually as:

$$
\boxed{
\min_{\text{design}}
J
}
$$

where:

$$
J
=
w_1J_{\text{cost}}
+
w_2J_{\text{mass}}
+
w_3J_{\text{cycle}}
+
w_4J_{\text{energy}}
+
w_5J_{\text{error}}
$$

subject to constraints:

$$
q_{\min}\le q\le q_{\max}
$$

$$
|\dot q|\le\dot q_{\max}
$$

$$
|\tau|\le\tau_{\max}
$$

$$
q(t)\in\mathcal C_{\text{free}}
$$

and safety requirements.

This makes robot design a constrained multi-objective optimization problem.

---

# 432–440 min — Design Trade-Off Example: Longer Arm

Suppose we increase link length.

Advantages:

- larger reach.

Disadvantages:

- larger gravity torque;
- larger inertia;
- more deflection;
- lower natural frequency.

So:

$$
\boxed{
\text{More Reach}
\leftrightarrow
\text{More Dynamic Difficulty}
}
$$

This is a fundamental mechanical trade-off.

---

# 440–448 min — Design Trade-Off Example: Higher Gear Ratio

Increase:

$$
N
$$

Advantages:

- higher joint torque;
- lower reflected load inertia at motor side.

Disadvantages:

- lower joint speed;
- more friction;
- lower backdrivability.

Again:

$$
\boxed{
\text{No design variable improves everything simultaneously.}
}
$$

---

# 448–456 min — Design Trade-Off Example: Higher Servo Gain

Increase:

$$
K_p
$$

Advantages:

- lower position error;
- higher stiffness.

Disadvantages:

- more vibration;
- noise sensitivity;
- resonance excitation.

Thus control tuning must respect the mechanics.

This is why robotics cannot be divided into isolated disciplines.

---

# 456–464 min — Final-Exam Style Question 1

Let us practice an integrated problem.

Suppose a two-link planar robot has:

$$
L_1=0.8\text{ m}
$$

$$
L_2=0.6\text{ m}
$$

Target:

$$
x=1.0\text{ m}
$$

$$
y=0.5\text{ m}
$$

First calculate:

$$
D
=
\frac{x^2+y^2-L_1^2-L_2^2}
{2L_1L_2}
$$

Substitute:

$$
D
=
\frac{1^2+0.5^2-0.8^2-0.6^2}
{2(0.8)(0.6)}
$$

$$
=
\frac{1.25-0.64-0.36}{0.96}
$$

$$
=
\frac{0.25}{0.96}
$$

$$
\boxed{
D\approx0.2604
}
$$

Since:

$$
|D|<1
$$

the target is reachable.

---

# 464–472 min — Final-Exam Style Question 1 Continued

Then:

$$
\theta_2
=
\operatorname{atan2}
\left(
\pm\sqrt{1-D^2},
D
\right)
$$

Compute:

$$
\sqrt{1-D^2}
\approx
\sqrt{1-0.0678}
$$

$$
\approx0.9655
$$

So one solution is approximately:

$$
\theta_2
=
\operatorname{atan2}(0.9655,0.2604)
$$

$$
\boxed{
\theta_2\approx74.9^\circ
}
$$

and the other is approximately:

$$
-74.9^\circ
$$

This illustrates multiple IK solutions.

---

# 472–480 min — Final-Exam Style Question 2

Suppose a joint has:

$$
J=3\text{ kg m}^2
$$

$$
B=2\text{ N m s/rad}
$$

Desired closed-loop:

$$
\omega_n=6\text{ rad/s}
$$

$$
\zeta=0.8
$$

For PD control:

$$
K_p=J\omega_n^2
$$

So:

$$
K_p=3(36)
$$

$$
\boxed{
K_p=108\text{ N m/rad}
}
$$

Then:

$$
K_d
=
2\zeta\omega_nJ-B
$$

$$
=
2(0.8)(6)(3)-2
$$

$$
=28.8-2
$$

$$
\boxed{
K_d=26.8\text{ N m s/rad}
}
$$

This combines dynamics and control.

---

# 480–488 min — Final-Exam Style Question 3

Suppose a payload force is:

$$
F=
\begin{bmatrix}
0\\
0\\
100
\end{bmatrix}
\text{ N}
$$

and the relevant Jacobian translational part is known.

Joint torque is:

$$
\boxed{
\tau=J^TF
}
$$

This is the fundamental force mapping.

If the problem gives $J$, simply multiply.

The important conceptual point is that end-effector force requirements become joint torque requirements through the Jacobian transpose.

---

# 488–496 min — Final-Exam Style Question 4

Suppose a motor drives a joint through:

$$
N=80
$$

with efficiency:

$$
\eta=0.9
$$

Required joint torque:

$$
\tau_j=720\text{ N m}
$$

Then:

$$
\tau_m
=
\frac{\tau_j}
{\eta N}
$$

$$
=
\frac{720}
{0.9(80)}
$$

$$
=
\frac{720}{72}
$$

$$
\boxed{
\tau_m=10\text{ N m}
}
$$

This is the first actuator-sizing step.

But we still need to check:

- speed;
- RMS torque;
- peak torque.

---

# 496–504 min — Final-Exam Style Question 5

Suppose load inertia is:

$$
J_L=4\text{ kg m}^2
$$

and:

$$
N=100
$$

Then reflected motor-side inertia is:

$$
J_{L,m}
=
\frac{4}{100^2}
$$

$$
\boxed{
J_{L,m}=0.0004\text{ kg m}^2
}
$$

If:

$$
J_m=0.0005\text{ kg m}^2
$$

then inertia ratio is:

$$
R_J
=
\frac{0.0004}{0.0005}
$$

$$
\boxed{
R_J=0.8
}
$$

This shows how gearing changes servo dynamics.

---

# 504–512 min — Final-Exam Style Question 6

Suppose contact surface stiffness is:

$$
K_e=50{,}000\text{ N/m}
$$

and robot penetrates by:

$$
\Delta x=2\text{ mm}
$$

Then:

$$
F=K_e\Delta x
$$

with:

$$
2\text{ mm}=0.002\text{ m}
$$

Therefore:

$$
F=50{,}000(0.002)
$$

$$
\boxed{
F=100\text{ N}
}
$$

This illustrates why small position errors can produce large forces during contact.

---

# 512–520 min — Final-Exam Style Question 7

Suppose:

$$
\text{MTBF}=2000\text{ h}
$$

and:

$$
\text{MTTR}=5\text{ h}
$$

Availability is:

$$
A
=
\frac{2000}
{2000+5}
$$

$$
\approx0.9975
$$

or:

$$
\boxed{
99.75\%
}
$$

This reminds us that reliability and maintainability are part of robot engineering.

---

# 520–528 min — Conceptual Final-Exam Question

Suppose a robot tracks very accurately at low speed but poorly at high speed.

What should you investigate?

Possible causes include:

- insufficient motor torque;
- dynamic coupling;
- Coriolis effects;
- trajectory acceleration;
- servo bandwidth;
- structural resonance.

This question tests systems thinking.

Do not answer every tracking problem with:

"Increase $K_p$."

You must identify the physical cause.

---

# 528–536 min — Another Conceptual Question

Suppose joint encoders show excellent tracking but TCP position is inaccurate.

What are possible causes?

- TCP calibration error;
- joint-zero error;
- DH parameter error;
- structural deflection;
- gearbox transmission error.

This teaches us the distinction between:

$$
\boxed{
\text{Servo Accuracy}
}
$$

and:

$$
\boxed{
\text{Cartesian Accuracy}
}
$$

---

# 536–544 min — Another Conceptual Question

Suppose the robot is collision-free in simulation but hits a fixture in reality.

Possible reasons:

- calibration error;
- CAD geometry mismatch;
- tool model error;
- payload geometry omitted;
- insufficient clearance margin.

Again, the issue is not necessarily path-planning theory.

It may be system integration.

---

# 544–552 min — Another Conceptual Question

Suppose a robot becomes unstable only when touching a stiff metal surface.

Possible reason?

Contact dynamics changed the closed-loop system.

A position controller stable in free space may interact badly with:

$$
K_e
$$

environment stiffness.

Appropriate solutions may include:

- lower force-loop gain;
- impedance control;
- added compliance.

This integrates force control and stability.

---

# 552–560 min — The Robot Engineer's Mental Checklist

Whenever you face a robot problem, ask:

### Geometry

Where is the robot?

### Kinematics

How do joint motions affect the tool?

### Dynamics

What forces and torques are required?

### Planning

How should it move safely?

### Control

How do we track the desired motion?

### Implementation

Can the hardware and software execute it reliably?

### Calibration

Does the mathematical model match the physical robot?

### Safety

What happens when something fails?

This checklist summarizes the entire course.

---

# 560–568 min — The Full Closed Loop

The complete robot system can be represented as:

$$
\boxed{
\text{Task}
\rightarrow
\text{Planner}
\rightarrow
\text{Trajectory}
\rightarrow
\text{Controller}
\rightarrow
\text{Actuator}
\rightarrow
\text{Robot}
}
$$

Feedback comes through:

$$
\boxed{
\text{Sensors}
\rightarrow
\text{State Estimate}
\rightarrow
\text{Controller}
}
$$

Environment interaction closes another loop.

So a robot is really a set of interacting feedback loops operating at different levels.

---

# 568–576 min — Final Integrated Design Example

Suppose you are asked to design a robot for handling 15 kg components with:

- 1.2 m reach;
- 6 DOF;
- 0.5 mm repeatability requirement;
- 6 s cycle time.

Your first steps should be:

1. define all task poses;
2. select articulated architecture;
3. choose preliminary link lengths;
4. verify IK reachability;
5. calculate worst-case gravity torque;
6. simulate dynamic trajectory;
7. size reducers and motors;
8. define encoders and brakes;
9. generate collision-free path;
10. define jerk-limited trajectory;
11. select servo architecture;
12. calibrate TCP and base;
13. validate full payload;
14. test safety;
15. conduct endurance test.

That is the practical use of the entire course.

---

# 576–584 min — Course-Level Summary by Chapter

## Chapter 1 — Introduction

We learned what a robot is.

$$
\boxed{
\text{Robot}
=
\text{Mechanism}
+
\text{Actuation}
+
\text{Sensing}
+
\text{Control}
+
\text{Computation}
}
$$

## Chapter 2 — Mechanism

We learned how the physical structure is built.

## Chapter 3 — Kinematics and Dynamics

We learned how the robot moves and what forces are required.

## Chapter 4 — Planning

We learned how to generate feasible motions.

## Chapter 5 — Control

We learned how to make the robot follow those motions and interact with the environment.

## Chapter 6 — Implementation

We learned how to turn all of that into a real working robot.

---

# 584–592 min — Final Formula Collection

Let us collect the equations I would want you to remember after this course.

Pose:

$$
\boxed{
T=
\begin{bmatrix}
R&p\\
0&1
\end{bmatrix}
}
$$

Forward kinematics:

$$
\boxed{
x=f(q)
}
$$

Velocity:

$$
\boxed{
\dot x=J(q)\dot q
}
$$

Force:

$$
\boxed{
\tau=J^TF
}
$$

Dynamics:

$$
\boxed{
M(q)\ddot q
+
C(q,\dot q)\dot q
+
g(q)
=
\tau
}
$$

Path:

$$
\boxed{
q=q(s)
}
$$

Trajectory:

$$
\boxed{
q=q(t)
}
$$

Tracking error:

$$
\boxed{
e=q_d-q
}
$$

PD control:

$$
\boxed{
\tau=K_pe+K_d\dot e
}
$$

Computed torque:

$$
\boxed{
\tau
=
M(q)
[\ddot q_d+K_d\dot e+K_pe]
+
C(q,\dot q)\dot q
+
g(q)
}
$$

These equations form the mathematical backbone of introductory robotics.

---

# 592–600 min — Final Conceptual Lessons

There are several lessons more important than memorizing formulas.

### Lesson 1

The robot is a system, not a collection of independent subjects.

### Lesson 2

Mechanics determine what control can achieve.

### Lesson 3

Calibration determines whether mathematics matches reality.

### Lesson 4

Planning and control must respect physical limits.

### Lesson 5

High performance without safety is not successful engineering.

### Lesson 6

Simulation is useful, but physical validation is essential.

### Lesson 7

Simple methods are often preferable when they meet the requirement reliably.

---

# 600–608 min — Final Comprehensive Review Questions

Please review these questions carefully.

1. What is the difference between a robot mechanism and a complete robot system?
2. Why should robot design start from task requirements?
3. How do you determine the required degrees of freedom?
4. What is the difference between revolute and prismatic joints?
5. What is a homogeneous transformation?
6. What is forward kinematics?
7. What is inverse kinematics?
8. Why can IK have multiple solutions?
9. What is a Jacobian?
10. What does a singularity mean physically?
11. What is manipulability?
12. What are the main terms in the robot dynamic equation?
13. What is the difference between Newton–Euler and Lagrangian dynamics?
14. Why are both peak and RMS torque important?
15. How does a gear ratio affect torque, speed, and reflected inertia?
16. What is configuration space?
17. What is the difference between path and trajectory?
18. What are the main path-planning algorithm families?
19. Why are quintic and S-curve trajectories useful?
20. What is independent joint control?
21. What is computed-torque control?
22. What is robust control?
23. What is adaptive control?
24. What is force control?
25. What is impedance control?
26. How do motor current and torque relate?
27. Why is deterministic real-time timing important?
28. Why are multi-axis drives synchronized?
29. What is TCP calibration?
30. What is the difference between accuracy and repeatability?
31. What is a digital twin?
32. What is virtual commissioning?
33. What is MTBF?
34. What is availability?
35. What is predictive maintenance?
36. Why must safety be considered at the system level?
37. Why must real robot performance be validated experimentally?
38. What is an error budget?
39. Why can a robot be repeatable but inaccurate?
40. Why is system integration often more difficult than deriving the individual equations?

---

# 608–615 min — Closing of the Course

Let me finish the course with one final thought.

When you first encounter robotics, it may appear to be a collection of difficult subjects:

- matrices;
- differential equations;
- mechanics;
- electronics;
- programming.

But these are not separate pieces.

They all answer different parts of one question:

> How can a machine sense its state, decide how to move, generate the required forces, and interact with the physical world accurately, safely, and reliably?

That is robotics.

The entire course can therefore be summarized by:

$$
\boxed{
\text{Sense}
\rightarrow
\text{Model}
\rightarrow
\text{Plan}
\rightarrow
\text{Control}
\rightarrow
\text{Act}
}
$$

with feedback:

$$
\boxed{
\text{Measure}
\rightarrow
\text{Correct}
\rightarrow
\text{Improve}
}
$$

And the final engineering objective is:

$$
\boxed{
\text{A robot that performs the required task safely, accurately, efficiently, and reliably.}
}
$$

That completes the integrated review of the course.



---
Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)