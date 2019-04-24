cd ~/simulation_ws
source install/setup.bash
roslaunch industrial_control simulate.launch

cd ~/simulation_ws
source install/setup.bash
rosrun industrial_control tasker.py
