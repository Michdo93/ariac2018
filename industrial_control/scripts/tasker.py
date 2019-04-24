#! /usr/bin/env python
import sys, math
from copy import deepcopy
sys.path.append('/home/user/simulation_ws/src/ariac/ariac_example/src/') #setting the python path
from ariac_example import ariac_example as ariac
import rospy
from osrf_gear.msg import Proximity

from osrf_gear.msg import Order
from osrf_gear.msg import VacuumGripperState
from osrf_gear.srv import AGVControl
from osrf_gear.srv import VacuumGripperControl
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import Trigger
from trajectory_msgs.msg import JointTrajectory
from trajectory_msgs.msg import JointTrajectoryPoint

class PerformTaskClass(ariac.MyCompetitionClass):
    def __init__(self):
        super(PerformTaskClass, self).__init__()
        self.beam_sub = rospy.Subscriber("/ariac/break_beam", Proximity, self.beam_breaker_callback)
        self.iter_num = 0
        self.goal_pos = None
        self.fetch_from_belt = False
        self.fetch_from_bin = False
        self.has_zeroed_on_belt = False
        self.do_work = False
        self.break_beam_state = False
        self.num_part_required = 0
        self.count = 0
        self.x_axis_step = 0.13
        self.task_list = [
            [2.5, 0.0, -1.2, 3.20, 3.5, -1.51, 0.0,0.0], # ready state
            [2.09, 0.25, -0.47, 3.2, 3.1, -1.51, 0.0,0.0], # pick gear_part
            [2.5, 0.25, -1.0, 3.2, 3.0, -1.51, 0.0,0.0], # lift gear_part
            [2.5, 2.0, -1.0, 1.5, 3.0, -1.51, 0.0,0.0], # goto AGV 1
            [1.02, 2.0, -0.27, 1.5, 4.0, -1.51, 0.0,0.0], # place on agv1::tray
            [2.6, 2.0, -1.0, 3.2, 3.0, -1.51, 0.0,0.0], # retract arm
            [2.6, 0.38, -1.0, 3.2, 3.0, -1.51, 0.0,0.0], # go to bin for another part (and iterate)
            
            #CONVEYOR BELT OPS
            [2.7, 1.88, -1.5, 0.0, 3.5,-1.51, 0.0,0.0], # take position by conveyor belt
            [1.7, 1.84, -0.8, 0.0, 3.7, -1.57, 0.0,0.0], # take position correction 1
            [1.65, 1.84, -0.7, 0.0, 3.7, -1.57, 0.0,0.0], # position gripper on belt
            [2.7, 1.84, -1.5, 1.5, 3.5,-1.51, 0.0,0.0], # lift off belt correction 1
            
            ]

    #Beam breaker callback
    def beam_breaker_callback(self, data): #sets a certain variable to initiate certain actions
        self.break_beam_state = data.object_detected
        
        
    def connect_callbacks(self):
        comp_state_sub = rospy.Subscriber(
            "/ariac/competition_state", String, self.comp_state_callback)
        order_sub = rospy.Subscriber("/ariac/orders", Order, self.order_callback)
        joint_state_sub = rospy.Subscriber(
            "/ariac/joint_states", JointState, self.joint_state_callback)
        gripper_state_sub = rospy.Subscriber(
            "/ariac/gripper/state", VacuumGripperState, self.gripper_state_callback)
            
        
    def send_arm_to_state(self, positions): #this override accepts multiple trajectories
        msg = JointTrajectory()
        msg.header.stamp = rospy.Time.now()
        msg.joint_names = self.arm_joint_names
        
        points_dict = dict()
        for idx,goal in enumerate(positions):
            key = 'point_' + str(idx)
            points_dict[key] = JointTrajectoryPoint()
            points_dict[key].positions = goal
            points_dict[key].time_from_start = rospy.Duration(float(idx + 1))
            
        msg.points = points_dict.values()
        rospy.loginfo("Sending commands:\n" + str(msg))
        self.joint_trajectory_publisher.publish(msg)


    def main(self, _do_work=True, _fetch_from_bin=True, _fetch_from_belt=True, _num_parts=2):
        self.connect_callbacks()
        rospy.loginfo("Setup complete.")
        ariac.start_competition() #start competition
    
        if not self.has_been_zeroed:
            self.has_been_zeroed = True
            rospy.logdebug("Setting arm to READY state...")
            super(PerformTaskClass, self).send_arm_to_state(self.task_list[0])
            rospy.sleep(1.5)
            self.do_work = _do_work #set to enable arm to do work
            self.fetch_from_bin = _fetch_from_bin #set to allow arm to fetch parts from the bin
            self.fetch_from_belt = _fetch_from_belt #set to allow arm to fetch parts from the conveyor belt
            self.num_part_required = _num_parts
    
    def execute(self):
        
        if self.do_work:
        
            if self.fetch_from_bin: # fetch from BIN
                for self.iter_num in range(self.num_part_required): 
                    #rospy.logdebug("Loop at: %s", self.iter_num)
                    
                    #fetch part
                    self.goal_pos = deepcopy(self.task_list[1])
                    #prev_val = self.goal_pos[1]
                    #linear_actuator_joint mod ---> to position on next item
                    self.goal_pos[1] = self.goal_pos[1] + (self.x_axis_step * self.iter_num)
                    #rospy.logdebug("Current item to be picked from ---> to: %s ---> %s", prev_val, self.goal_pos[1] )
                    
                    if self.iter_num % 2 == 0:
                        #elbow_joint modification
                        self.task_list[4][0] = self.task_list[4][0] + (self.x_axis_step * self.iter_num)
                    else:
                        #elbow_joint modification
                        self.task_list[4][0] = self.task_list[4][0] - (self.x_axis_step * self.iter_num)
                    
                    super(PerformTaskClass, self).send_arm_to_state(self.goal_pos)
                    rospy.logdebug("FETCHING PART ...")
                    rospy.sleep(1.0)
                    ariac.control_gripper(True) #enable gripper
                    rospy.sleep(0.2)
                    
                    
                    #deliver part to AGV1 tray
                    self.send_arm_to_state(self.task_list[2:5])
                    rospy.logdebug("DELIVERING PART ...")
                    rospy.sleep(3.0)
                    ariac.control_gripper(False) #disable gripper
                    rospy.sleep(0.2)
                    
                    #retract and go back for next gear_part
                    rospy.logdebug("RETURNING TO BIN ...")
                    super(PerformTaskClass, self).send_arm_to_state(self.task_list[5])
                    rospy.sleep(1.0)
                    super(PerformTaskClass, self).send_arm_to_state(self.task_list[6])
                    rospy.sleep(1.0)
                
            
            
            if self.fetch_from_belt: #fetch from CONVEYOR BELT
                self.fetch_from_bin = False #preventive measure
                if not self.has_zeroed_on_belt:
                    #take position by conyevor belt
                    rospy.logdebug("POSITIONING BY C.BELT ...")
                    self.send_arm_to_state(self.task_list[7:9])
                    rospy.sleep(1.5)
                    self.has_zeroed_on_belt = True
                
                
                #wait for signal from the beam_breaker sensor
                if self.break_beam_state:
                    rospy.sleep(0.3)
                    #enable gripper
                    ariac.control_gripper(True)
                    #begin to lower the arm
                    rospy.logdebug("LOWERING ...")
                    self.goal_pos = deepcopy(self.task_list[9])
                    self.goal_pos[2] = -0.66
                    super(PerformTaskClass, self).send_arm_to_state(self.goal_pos)
                    rospy.sleep(1.2)
                    
                    if not self.current_gripper_state.attached:
                        rospy.logdebug("FAILED, RE-POSITIONING GRIPPER ...")
                        super(PerformTaskClass, self).send_arm_to_state(self.task_list[9])
                        rospy.sleep(0.5)
                    
                    rospy.logdebug("LIFT OFF BELT ...")
                    super(PerformTaskClass, self).send_arm_to_state(self.task_list[7])
                    rospy.sleep(1.0)
                    
                    if not self.current_gripper_state.attached:
                        rospy.logdebug("FAILED, RE-POSITIONING GRIPPER ...")
                        super(PerformTaskClass, self).send_arm_to_state(self.task_list[9])
                        rospy.sleep(0.5)
                    
                    #deliver payload to tray
                    rospy.logdebug("DELIVERING PART ...")
                    self.goal_pos = deepcopy(self.task_list[4])
                    self.goal_pos[3] = 1.65 - (self.count * self.x_axis_step) #part positioning on tray
                    self.send_arm_to_state([self.task_list[10],self.goal_pos])
                    rospy.sleep(1.5)
                    #enable gripper
                    ariac.control_gripper(False)
                    rospy.sleep(0.2)
                    
                    #retract arm
                    rospy.logdebug("RETURNING TO BELT ...")
                    self.send_arm_to_state([self.task_list[7], self.task_list[9]])
                    rospy.sleep(1.0)
                    self.count += 1
                    
            
            if (self.count == self.num_part_required) or self.fetch_from_bin:
                self.do_work = False
                rospy.logdebug("WORK COMPLETED !!")
                super(PerformTaskClass, self).send_arm_to_state(self.task_list[7])
                rospy.sleep(1.0)
            
                #now cause AGV to move
                ariac.control_agv(1, self.received_orders[0].kits[0].kit_type)
        


if __name__ == '__main__':
    rospy.init_node("perform_task_node", log_level=rospy.DEBUG)
    rate = rospy.Rate(1)
    my_task = PerformTaskClass()
    my_task.main() ##perform necessary startup procedures
    try:
        while not rospy.is_shutdown():
            my_task.execute() #execute task(s)
    except rospy.exceptions.ROSInterruptException:
        rospy.loginfo("Program Ended!")
        